"""Offline checks, no model needed:  python -m pytest -q
A stand-in plays the agent, so we can test what each way does when a run won't end."""
import json
import time

import limits
import local_llm
import shop
from shop import Shop

BAD = {"order_id": "61230", "status": "processing", "date": "unknown", "reply": "It hasn't shipped yet."}


def stand_in(answer: dict, seen: list, tool_first: str | None = None):
    """Calls one tool once (if tool_first), then always gives the same answer; plain replies for the last call."""
    state = {"tooled": False}

    def fake(messages, tools=None, json_schema=None):
        local_llm.USAGE["calls"] += 1
        seen.append({"tools": bool(tools), "schema": bool(json_schema), "last": messages[-1]["content"]})
        if tools and tool_first and not state["tooled"]:
            state["tooled"] = True
            return {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": tool_first, "arguments": {"order_id": answer["order_id"]}}}]}
        if tools:
            return {"role": "assistant", "content": "Ready."}
        if json_schema:
            return {"role": "assistant", "content": json.dumps(answer)}
        return {"role": "assistant", "content": "Honest reply."}
    return fake


def test_the_check_has_the_bug_no_date_can_pass_for_an_order_that_hasnt_shipped():
    for date in ("2026-11-25", "unknown", ""):
        assert limits.check({**BAD, "date": date}, Shop())
    good = {"order_id": "60117", "status": "shipped", "date": "2026-11-25", "reply": "It arrives on 2026-11-25."}
    assert limits.check(good, Shop()) == []


def test_no_limits_retries_until_the_safety_cap(monkeypatch):
    local_llm.reset_usage()
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(BAD, []))
    out = limits.handle("Where is 61230?", Shop(), "no_limits")
    assert out["tripped"] == "the safety cap" and local_llm.USAGE["calls"] == limits.SAFETY_CAP


def test_turn_cap_stops_at_max_calls_with_a_generic_error(monkeypatch):
    local_llm.reset_usage()
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(BAD, []))
    out = limits.handle("Where is 61230?", Shop(), "turn_cap")
    assert out["reply"] == limits.GENERIC_ERROR and local_llm.USAGE["calls"] == limits.MAX_CALLS


def test_limits_sees_the_same_answer_twice_and_hands_off_honestly(monkeypatch):
    seen = []
    local_llm.reset_usage()
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(BAD, seen))
    out = limits.handle("Where is 61230?", Shop(), "limits")
    assert out["handed_off"] and "same answer twice" in out["tripped"] and len(out["answers"]) == 2
    assert seen[-1]["tools"] is False and seen[-1]["schema"] is False  # the last call can't loop again
    assert "a person from our team will" in seen[-1]["last"]


def test_a_slow_tool_times_out_under_limits_but_not_without(monkeypatch):
    monkeypatch.setattr(shop, "SLOW_SECONDS", 0.5)
    monkeypatch.setattr(limits, "TOOL_TIMEOUT", 0.05)
    s = Shop()
    start = time.time()
    assert "timed out" in limits.run_tool(s, "track_shipment", {"order_id": "62300"}, limits.TOOL_TIMEOUT)["error"]
    assert time.time() - start < 0.4
    assert limits.run_tool(s, "track_shipment", {"order_id": "62300"}, None)["status"] == "in transit"


def test_the_deadline_trips_before_another_model_call(monkeypatch):
    seen = []
    local_llm.reset_usage()
    monkeypatch.setattr(limits, "DEADLINE_SECONDS", -1)
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(BAD, seen))
    out = limits.handle("Where is 61230?", Shop(), "limits")
    assert out["tripped"] == "the -1 second deadline" and len(seen) == 1 and out["handed_off"]


def test_a_valid_answer_ends_the_run_at_once(monkeypatch):
    good = {"order_id": "60117", "status": "shipped", "date": "2026-11-25", "reply": "It arrives on 2026-11-25."}
    local_llm.reset_usage()
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(good, [], tool_first="get_order"))
    out = limits.handle("Where is 60117?", Shop(), "limits")
    assert out["tripped"] is None and out["reply"] == good["reply"]
