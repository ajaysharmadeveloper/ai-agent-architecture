"""A knowledge graph of the shop's products, parts and suppliers, built FROM the wiki text by the model.

Three kinds of edge:
    product  --USES-->  part        "AX-220"        USES  "LC-500"
    supplier --MAKES--> part        "Volta Cells"   MAKES "LC-500"
    part     --IS_A-->  kind        "LC-500"        IS_A  "battery cell"

Indexing (once): the model reads each wiki section and writes down the edges it states.
Querying (every question): plain lookups that follow edges, so "every product that uses X" is a full,
exact list, not the 3 chunks that happened to be closest.

Try it:
    python graph.py            # extract the graph, print it, and score it against the hand-written truth
"""
import json
import re
from pathlib import Path

import local_llm
from chunking import heading_chunks, load_docs

WIKI_DIR = Path(__file__).parent / "ops_wiki"
GRAPH_FILE = Path(__file__).parent / "graph.json"
REVIEW_FILE = Path(__file__).parent / "review.json"


def reviewed(edges) -> list:
    """The extracted edges plus a person's fixes from review.json (only the sections check() flagged)."""
    fix = json.loads(REVIEW_FILE.read_text())
    out = {tuple(e) for e in edges} - {tuple(e) for e in fix["remove"]}
    return sorted(out | {tuple(e) for e in fix["add"]})
EDGE_PAGES = ("products-and-parts", "suppliers")

PART = re.compile(r"\b(?:DR|LC|BT|UC|CB|MC|NC|SP)-\d+\b")

EXTRACT_SYSTEM = (
    "You turn one section of a parts wiki into graph edges. Use exactly three relations: "
    "USES, from a product (like AX-220 or BX-100) to a part code it is built with; "
    "MAKES, from a supplier company to a part code it makes; "
    "IS_A, from a part code to what kind of part it is, in two or three plain words (battery cell, Bluetooth module). "
    "Part codes look like DR-40, LC-500, BT-53, UC-2. "
    "The first line of the section says what the section is about, after the > sign. In a product section, "
    "every USES edge starts at THAT product, even when the text says it was built from another product. "
    "Only write an edge the text states. If the text says a product does NOT have a part, write no edge for it. "
    'Reply with JSON only: {"edges": [["AX-220", "USES", "LC-500"], ["Volta Cells", "MAKES", "LC-500"], '
    '["LC-500", "IS_A", "battery cell"]]}'
)
RELATIONS = ("USES", "MAKES", "IS_A")
MAX_REPAIRS = 2   # repair calls per section, after the first extraction


def parse_edges(text: str) -> list[tuple[str, str, str]]:
    """The model's JSON, read strictly. Unreadable output is an error, not a silent empty graph."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"the extractor did not reply with JSON: {text!r}")
    edges = []
    for edge in json.loads(match.group())["edges"]:
        if len(edge) != 3 or edge[1] not in RELATIONS:
            raise ValueError(f"not a USES, MAKES or IS_A edge: {edge!r}")
        edges.append((edge[0].strip(), edge[1], edge[2].strip()))
    return edges


def negated(text: str) -> set[str]:
    """Part codes the text says a product does NOT have ("so it has no UC-2"). Not having a part is not an edge."""
    return set(re.findall(r"\bno\s+(?:\w+\s+){0,2}?((?:DR|LC|BT|UC|CB|MC|NC|SP)-\d+)", text))


def section_problems(subject: str, text: str, edges) -> list[str]:
    """What a section's edges are missing, checked against the section's own text: the product in the heading
    must have USES edges, and every part code the text names must appear in an edge and have an IS_A kind."""
    problems = []
    if re.fullmatch(r"(?:AX|BX)-\d+(?: Pro)?", subject) and not any(e[0] == subject and e[1] == "USES" for e in edges):
        problems.append(f"there are no USES edges starting at {subject}")
    named = {x for e in edges for x in (e[0], e[2])}
    kinds = {e[0] for e in edges if e[1] == "IS_A"}
    for part in sorted(set(PART.findall(text)) - negated(text)):
        if part not in named:
            problems.append(f"part {part} is in the text but in no edge")
        elif part not in kinds:
            problems.append(f"part {part} has no IS_A edge")
    return problems


def extract(chat=local_llm.chat) -> dict:
    """One model call per wiki section, plus up to MAX_REPAIRS repair calls for a section whose edges fail its own
    check (the problems are sent back as feedback). The attempt with the fewest problems is kept.
    The subject of each section (its heading) is passed explicitly, so "starts from the AX-220 build" can't
    move the AX-220 Pro's parts onto the AX-220."""
    docs = load_docs(WIKI_DIR)
    sections = heading_chunks({name: docs[name] for name in EDGE_PAGES})
    edges, tokens, repaired = set(), 0, []
    for chunk in sections:
        subject = chunk.text.split("\n", 1)[0].split(" > ", 1)[1]
        user = f"Section subject: {subject}\n\n{chunk.text}"
        reply = chat(EXTRACT_SYSTEM, user)
        tokens += reply["prompt_tokens"]
        got = set(parse_edges(reply["text"]))
        attempts = [(section_problems(subject, chunk.text, got), got)]
        while attempts[-1][0] and len(attempts) <= MAX_REPAIRS:
            fix = chat(EXTRACT_SYSTEM, f"{user}\n\nYour last answer was checked and these are missing: "
                       f"{'; '.join(attempts[-1][0])}. Write the complete edge list for this section again.")
            tokens += fix["prompt_tokens"]
            again = set(parse_edges(fix["text"]))
            attempts.append((section_problems(subject, chunk.text, again), again))
        best_problems, got = min(attempts, key=lambda a: len(a[0]))   # first attempt wins a tie
        if len(attempts) > 1:
            repaired.append({"section": chunk.chunk_id, "problems": attempts[0][0], "attempts": len(attempts),
                             "still_missing": best_problems})
        edges |= got
    return {"edges": sorted(edges), "sections": len(sections), "prompt_tokens": tokens, "repaired": repaired}


class Graph:
    def __init__(self, edges):
        self.edges = {tuple(e) for e in edges}

    def products(self) -> list[str]:
        return sorted({s for s, r, _ in self.edges if r == "USES"})

    def parts_of(self, product: str) -> list[str]:
        return sorted({o for s, r, o in self.edges if r == "USES" and s.lower() == product.lower()})

    def products_using(self, part: str) -> list[str]:
        return sorted({s for s, r, o in self.edges if r == "USES" and o.lower() == part.lower()})

    def parts_made_by(self, supplier: str) -> list[str]:
        return sorted({o for s, r, o in self.edges if r == "MAKES" and s.lower() == supplier.lower()})

    def suppliers_of(self, part: str) -> list[str]:
        return sorted({s for s, r, o in self.edges if r == "MAKES" and o.lower() == part.lower()})

    def parts_of_kind(self, product: str, kind: str) -> list[str]:
        """The product's parts whose kind mentions the word (battery, driver, Bluetooth...)."""
        return [p for p in self.parts_of(product) if kind.lower() in self.kind_of(p).lower()]

    def kind_of(self, part: str) -> str:
        kinds = sorted({o for s, r, o in self.edges if r == "IS_A" and s.lower() == part.lower()})
        return " / ".join(kinds) if kinds else "unknown"


def check(edges, wiki_text: str) -> list[str]:
    """Cheap checks that catch a broken extraction before anyone asks it a question:
    every product with its own section has USES edges, and every part code in the wiki is in the graph."""
    g = Graph(edges)
    problems = []
    for product in re.findall(r"^## ((?:AX|BX)-\d+(?: Pro)?)$", wiki_text, re.M):
        if not g.parts_of(product):
            problems.append(f"product {product} has a section but no USES edges")
    seen = {x for e in g.edges for x in (e[0], e[2])}
    for part in sorted(set(PART.findall(wiki_text))):
        if part not in seen:
            problems.append(f"part {part} is in the wiki but not in the graph")
    return problems


# The truth, written by hand from the wiki, used ONLY to score the extraction and to compute expected answers.
TRUE_USES = {
    "AX-200": ["DR-40", "CB-35"],
    "AX-210": ["DR-40", "UC-2", "MC-7"],
    "AX-220": ["DR-40", "LC-500", "BT-53", "UC-2"],
    "AX-220 Pro": ["DR-40", "LC-500", "BT-53", "UC-2", "NC-9"],
    "AX-250": ["DR-12", "LC-120", "BT-53"],
    "AX-300": ["DR-50", "LC-900", "BT-53", "UC-2"],
    "BX-100": ["SP-5", "LC-500", "BT-53"],
    "BX-120": ["SP-12", "LC-900", "BT-53"],
    "BX-150": ["SP-30", "LC-900", "BT-53", "UC-2"],
}
TRUE_MAKES = {
    "Volta Cells": ["LC-500", "LC-120"],
    "Northwind Power": ["LC-900"],
    "Sonic Parts": ["DR-40", "DR-12", "DR-50"],
    "BlueLink": ["BT-53"],
    "Portline": ["UC-2", "CB-35"],
    "Kestrel Audio": ["NC-9", "MC-7", "SP-5", "SP-12", "SP-30"],
}
TRUE_EDGES = {(p, "USES", x) for p, xs in TRUE_USES.items() for x in xs} | {
    (s, "MAKES", x) for s, xs in TRUE_MAKES.items() for x in xs}
TRUTH = Graph(TRUE_EDGES)


def score(edges) -> dict:
    got = {tuple(e) for e in edges if e[1] != "IS_A"}   # kinds are free text, scored by eye in the run file
    right = got & TRUE_EDGES
    return {"extracted": len(got), "true": len(TRUE_EDGES), "right": len(right),
            "wrong": sorted(got - TRUE_EDGES), "missed": sorted(TRUE_EDGES - got)}


if __name__ == "__main__":
    result = extract()
    GRAPH_FILE.write_text(json.dumps(result, indent=1))
    s = score(result["edges"])
    print(f"read {result['sections']} wiki sections, {result['prompt_tokens']} tokens")
    for r in result["repaired"]:
        print(f"repaired {r['section']} in {r['attempts'] - 1} call(s): {'; '.join(r['problems'])} -> still missing: {r['still_missing'] or 'nothing'}")
    print(f"extracted {s['extracted']} edges, {s['right']} of the {s['true']} true edges")
    print(f"wrong edges ({len(s['wrong'])}): {s['wrong']}")
    print(f"missed edges ({len(s['missed'])}): {s['missed']}")
    kinds = sorted({(e[0], e[2]) for e in result["edges"] if e[1] == "IS_A"})
    print(f"part kinds ({len(kinds)}): {kinds}")
    wiki = "\n".join(load_docs(WIKI_DIR)[name] for name in EDGE_PAGES)
    problems = check(result["edges"], wiki)
    print(f"graph check: {'OK' if not problems else '; '.join(problems)}")
    print(f"saved to {GRAPH_FILE.name}")
