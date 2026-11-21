"""Checks that run anywhere: no Ollama, no model. A toy embedder and a scripted stand-in for the model.

    python -m pytest test_agentic.py -q
"""
import math
import zlib
from collections import Counter

import pytest

import agentic
from agentic import MAX_SEARCHES, HelpCentre, parse_plan
from chunking import heading_chunks, load_docs
from questions import MULTI_HOP, SINGLE_HOP, is_right
from search import tokens

CHUNKS = heading_chunks(load_docs())


def toy_embed(texts):
    vectors = []
    for text in texts:
        buckets = [0.0] * 64
        for word, count in Counter(tokens(text)).items():
            buckets[zlib.crc32(word.encode()) % 64] += count
        length = math.sqrt(sum(x * x for x in buckets)) or 1.0
        vectors.append([x / length for x in buckets])
    return vectors


def test_every_multi_hop_fact_sits_in_exactly_one_section():
    for q in MULTI_HOP:
        for fact in q["facts"]:
            assert sum(fact in c.text for c in CHUNKS) == 1, fact


def test_every_multi_hop_question_needs_more_than_one_section():
    for q in MULTI_HOP:
        homes = {next(c.chunk_id for c in CHUNKS if f in c.text) for f in q["facts"]}
        assert len(homes) >= 2, q["q"]


def test_single_hop_set_is_lesson_18s_22():
    assert len(SINGLE_HOP) == 22


def test_is_right_needs_every_says_all_phrase():
    q = {"says": ["24"], "says_all": ["18 months"]}
    assert is_right("Up to 24 hours, and it is covered for 18 months.", q)
    assert not is_right("Up to 24 hours.", q)


def test_parse_plan_reads_json_and_rejects_anything_else():
    assert parse_plan('{"searches": ["hard carry case headphone", "AX-220 Pro warranty"]}') == [
        "hard carry case headphone", "AX-220 Pro warranty"]
    with pytest.raises(ValueError):
        parse_plan("I would search for the warranty.")


def test_agent_searches_again_with_what_the_first_search_found():
    """The model is scripted: first it searches for the case, then for the model the case belongs to."""
    help_centre = HelpCentre(embed=toy_embed)
    turns = iter([
        {"tool_calls": [{"function": {"name": "search_help_centre", "arguments": {"query": "headphone with a hard carry case"}}}]},
        {"tool_calls": [{"function": {"name": "search_help_centre", "arguments": {"query": "AX-220 Pro warranty"}}}]},
        {"content": "The AX-220 Pro is covered for 18 months."},
    ])
    seen = []

    def scripted(messages, tools):
        seen.append(list(messages))
        return {"message": {"role": "assistant", "content": "", **next(turns)}, "prompt_tokens": 100}

    r = agentic.agent(help_centre, "How long is the warranty on the headphone that comes with a hard carry case?", scripted)
    assert r["searches"] == ["headphone with a hard carry case", "AX-220 Pro warranty"]
    assert r["model_calls"] == 3 and r["prompt_tokens"] == 300
    # the second model call could see the first search's result
    assert any(m["role"] == "tool" for m in seen[1])


def test_agent_stops_offering_the_tool_after_the_search_limit():
    help_centre = HelpCentre(embed=toy_embed)
    offered = []

    def greedy(messages, tools):
        offered.append(tools is not None)
        if tools:
            return {"message": {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "search_help_centre", "arguments": {"query": "warranty"}}}]}, "prompt_tokens": 10}
        return {"message": {"role": "assistant", "content": "done"}, "prompt_tokens": 10}

    r = agentic.agent(help_centre, "anything", greedy)
    assert len(r["searches"]) == MAX_SEARCHES
    assert offered == [True] * MAX_SEARCHES + [False]
    assert r["answer"] == "done"
