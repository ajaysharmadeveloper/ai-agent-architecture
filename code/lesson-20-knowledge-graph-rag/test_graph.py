"""Checks that run anywhere: no Ollama, no model.

    python -m pytest test_graph.py -q
"""
import json
import math
import re
import zlib
from collections import Counter

import pytest

import kg_agent
from chunking import heading_chunks, load_docs
from graph import EDGE_PAGES, TRUE_EDGES, negated, section_problems, extract, TRUE_MAKES, TRUE_USES, TRUTH, WIKI_DIR, Graph, check, parse_edges, score
from questions import RELATIONSHIP, grade
from search import tokens

WIKI = load_docs(WIKI_DIR)


def toy_embed(texts):
    out = []
    for text in texts:
        b = [0.0] * 64
        for w, c in Counter(tokens(text)).items():
            b[zlib.crc32(w.encode()) % 64] += c
        n = math.sqrt(sum(x * x for x in b)) or 1.0
        out.append([x / n for x in b])
    return out


def test_the_truth_matches_the_wiki_text():
    """Every hand-written edge is stated in its product's or supplier's own section."""
    sections = {c.text.split("\n")[0].split(" > ")[1]: c.text for c in heading_chunks(WIKI)}
    for product, parts in TRUE_USES.items():
        stated = set(re.findall(r"\b[A-Z]{2}-\d+\b", sections[product])) - {"AX-220", "AX-200"}
        assert set(parts) <= stated, product
    for supplier, parts in TRUE_MAKES.items():
        for part in parts:
            assert part in sections[supplier], (supplier, part)


def test_negations_in_the_wiki_are_not_edges():
    assert "UC-2" not in TRUTH.parts_of("BX-100")      # "so it has no UC-2"
    assert "UC-2" not in TRUTH.parts_of("AX-250")      # "not over USB-C"


def test_parse_edges_rejects_unknown_relations():
    assert parse_edges('{"edges": [["AX-220", "USES", "LC-500"]]}') == [("AX-220", "USES", "LC-500")]
    with pytest.raises(ValueError):
        parse_edges('{"edges": [["AX-220", "CONTAINS", "LC-500"]]}')
    with pytest.raises(ValueError):
        parse_edges("AX-220 uses LC-500")


def test_score_counts_wrong_and_missed_edges():
    edges = set(TRUE_EDGES) - {("BX-150", "USES", "UC-2")} | {("BX-100", "USES", "UC-2")}
    s = score(edges)
    assert s["right"] == len(TRUE_EDGES) - 1
    assert s["wrong"] == [("BX-100", "USES", "UC-2")] and s["missed"] == [("BX-150", "USES", "UC-2")]


def test_every_relationship_answer_is_spread_over_more_than_three_sections_or_needs_a_join():
    """The point of the lesson: these answers don't sit in one top-3 search result."""
    hard = [q for q in RELATIONSHIP if q["kind"] == "products" and len(q["expect"]) > 3]
    assert len(hard) >= 5


def test_grade_wants_exactly_the_set():
    q = RELATIONSHIP[0]   # LC-500
    assert grade("The AX-220, AX-220 Pro and BX-100.", q)["right"]
    assert not grade("The AX-220 and AX-220 Pro.", q)["right"]
    assert not grade("The AX-220, AX-220 Pro, BX-100 and BX-120.", q)["right"]


def test_graph_agent_chains_supplier_to_parts_to_products():
    kb = kg_agent.Knowledge(embed=toy_embed, graph=Graph(TRUE_EDGES))
    turns = iter([
        [{"function": {"name": "parts_made_by", "arguments": {"supplier": "Volta Cells"}}}],
        [{"function": {"name": "products_using", "arguments": {"part": "LC-500"}}},
         {"function": {"name": "products_using", "arguments": {"part": "LC-120"}}}],
        None,
    ])

    def scripted(messages, tools):
        calls = next(turns)
        if calls is None:
            return {"message": {"role": "assistant", "content": "AX-220, AX-220 Pro, AX-250 and BX-100."}, "prompt_tokens": 5}
        return {"message": {"role": "assistant", "content": "", "tool_calls": calls}, "prompt_tokens": 5}

    r = kg_agent.graph(kb, "If Volta Cells stopped shipping, which products could we no longer build?", scripted)
    assert r["steps"][0].startswith('parts_made_by(Volta Cells) -> [{"part": "LC-120", "kind": "unknown"}, {"part": "LC-500"')
    assert grade(r["answer"], RELATIONSHIP[1])["right"]


def test_check_catches_a_product_the_extraction_dropped():
    wiki = "\n".join(WIKI[n] for n in EDGE_PAGES)
    assert check(TRUE_EDGES, wiki) == []
    dropped = {e for e in TRUE_EDGES if e[0] != "AX-220 Pro"}
    assert check(dropped, wiki) == ["product AX-220 Pro has a section but no USES edges"]


def test_negative_question_grades_the_no_battery_sentence():
    q = next(x for x in RELATIONSHIP if "no battery" in x["q"])
    a = "The AX-220, AX-250 and AX-300 have one. The products that have no battery are AX-200 and AX-210."
    assert grade(a, q)["right"]
    assert grade("The AX-210 and the AX-200 have no battery at all.", q)["right"]
    assert not grade("The products with a battery are AX-220 and BX-100. The products without a battery are AX-210.", q)["right"]


def test_section_problems_flag_a_dropped_product_and_unkinded_parts():
    text = "Products and parts > AX-220 Pro\nThe AX-220 Pro starts from the AX-220 build: the DR-40 driver."
    edges = {("AX-220", "USES", "DR-40")}
    assert section_problems("AX-220 Pro", text, edges) == [
        "there are no USES edges starting at AX-220 Pro", "part DR-40 has no IS_A edge"]


def test_extract_repairs_a_failing_section_once_with_the_problems_as_feedback():
    seen = []

    def scripted(system, user):
        seen.append(user)
        if "AX-220 Pro" in user.split("\n", 1)[0] and "was checked" not in user:
            return {"text": '{"edges": [["AX-220", "USES", "NC-9"]]}', "prompt_tokens": 1}
        subject = user.split("\n", 1)[0].removeprefix("Section subject: ")
        parts = sorted(set(re.findall(r"\b(?:DR|LC|BT|UC|CB|MC|NC|SP)-\d+\b", user.split("Your last answer")[0])))
        rel = "USES" if re.fullmatch(r"(?:AX|BX)-\d+(?: Pro)?", subject) else "MAKES"
        edges = [[subject, rel, p] for p in parts] + [[p, "IS_A", "part"] for p in parts]
        return {"text": '{"edges": ' + json.dumps(edges) + "}", "prompt_tokens": 1}

    result = extract(scripted)
    pro = [r for r in result["repaired"] if r["section"] == "products-and-parts#3"]
    assert pro and "there are no USES edges starting at AX-220 Pro" in pro[0]["problems"]
    assert pro[0]["still_missing"] == []
    assert ("AX-220 Pro", "USES", "NC-9") in result["edges"]


def test_a_part_the_text_says_is_missing_is_not_a_problem():
    text = "Products and parts > BX-100\nIt charges over micro USB, so it has no UC-2. It uses the SP-5 speaker driver."
    assert negated(text) == {"UC-2"}
    edges = {("BX-100", "USES", "SP-5"), ("SP-5", "IS_A", "speaker driver")}
    assert section_problems("BX-100", text, edges) == []


def test_named_queries_walk_the_hops_on_the_true_graph():
    g = Graph(TRUE_EDGES | {(p, "IS_A", k) for p, k in [("LC-500", "battery cell"), ("LC-120", "battery cell"), ("LC-900", "battery cell"),
                                                      ("BT-53", "Bluetooth module"), ("DR-40", "driver")]})
    q = kg_agent.QUERIES
    assert q["products_affected_by_supplier"](g, {"supplier": "Volta Cells"}) == RELATIONSHIP[1]["expect"]
    assert q["supplier_of_part_kind_in_product"](g, {"product": "BX-120", "kind": "battery"}) == ["Northwind Power"]
    assert q["products_without_part_kind"](g, {"kind": "battery"}) == ["AX-200", "AX-210"]
    assert q["suppliers_of_product"](g, {"product": "AX-220 Pro"}) == RELATIONSHIP[6]["expect"]
    assert q["products_using_all_parts"](g, {"parts": "NC-9, LC-500"}) == ["AX-220 Pro"]
