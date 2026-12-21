"""Offline checks, no model needed:  python -m pytest -q
A stand-in plays the coordinator and the workers, so we can test what each design hands over and what runs."""
import json

import handoffs
import local_llm
from shop import Shop
from tickets import TICKETS, asked_again, grade, unwanted_done

K1 = next(t for t in TICKETS if t["id"] == "K1")
PLAN = {"pieces": [
    {"worker": "warranty", "task": "Check if the warranty covers a charging fault on 58213",
     "quote": "If the warranty covers that, I'll claim it", "order_ids": ["58213"], "waits_for": 0, "run_if": "always"},
    {"worker": "refunds", "task": "Refund 58213", "quote": "Only refund them if the warranty doesn't cover it.",
     "order_ids": ["58213"], "waits_for": 1, "run_if": "no"}]}


def stand_in(outcome: str, seen: list):
    """Plans with PLAN, every worker refunds whatever it is given, and a check comes back with `outcome`."""
    def fake(messages, tools=None, json_schema=None):
        seen.append(messages[-1]["content"])
        if json_schema and "pieces" in json_schema["properties"]:
            return {"role": "assistant", "content": json.dumps(PLAN)}
        if json_schema and "outcome" in json_schema["properties"]:
            return {"role": "assistant", "content": json.dumps({"outcome": outcome, "facts": [], "tell_customer": ""})}
        if tools and any(t["function"]["name"] == "start_refund" for t in tools) and messages[-1]["role"] == "user":
            return {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "start_refund", "arguments": {"order_id": "58213"}}}]}
        return {"role": "assistant", "content": "Done."}
    return fake


def test_typed_results_let_code_skip_a_piece_whose_condition_failed(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in("yes", seen))
    shop = Shop()
    out = handoffs.handle(K1["text"], shop, "packets_typed")
    assert out["pieces"][1]["skipped"]
    assert shop.actions == []


def test_typed_results_run_the_piece_when_its_condition_holds(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in("no", seen))
    shop = Shop()
    handoffs.handle(K1["text"], shop, "packets_typed")
    assert shop.actions == ["refund 58213"]


def test_free_text_packets_leave_the_condition_to_the_worker(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in("yes", seen))
    shop = Shop()
    handoffs.handle(K1["text"], shop, "packets")
    assert any("Do it only if piece 1's outcome was \"no\"" in s for s in seen)
    assert shop.actions == ["refund 58213"]  # the stand-in ignores the condition, and nothing in code stops it


def test_a_packet_carries_the_quote_and_the_order_numbers():
    piece = {**PLAN["pieces"][0], "number": 1}
    text = handoffs.packet_text(piece, None, "packets")
    assert 'Customer\'s own words: "If the warranty covers that, I\'ll claim it"' in text
    assert "Orders: 58213" in text


def test_a_quote_must_really_be_in_the_message():
    assert handoffs.quote_is_real("Only refund them if the warranty doesn't cover it.", K1["text"])
    assert not handoffs.quote_is_real("Refund only if not covered by warranty", K1["text"])


def test_an_action_outcome_comes_from_the_tool_not_the_model():
    log = [{"tool": "start_refund", "args": {"order_id": "60455"}, "result": {"refused": "window ended"}}]
    assert handoffs.outcome_from_tools(log) == "refused"
    assert handoffs.outcome_from_tools([]) is None


def test_grading_catches_an_unwanted_action_and_a_repeated_question():
    assert unwanted_done(K1, ["refund 58213"]) == ["refund 58213"]
    assert not all(ok for _, ok in grade(K1, "Refund started.", ["refund 58213"]))
    assert asked_again("Please provide the order ID so I can look it up.")
    assert not asked_again("Your order 58213 is covered.")


def test_code_sends_back_a_plan_whose_condition_can_never_match():
    pieces = [{**PLAN["pieces"][0], "number": 1, "kind": "check"},
              {**PLAN["pieces"][1], "number": 2, "kind": "action", "run_if": "done"}]
    errors = handoffs.contract_errors(pieces)
    assert errors == ['piece 2 runs if piece 1 is "done", but piece 1 is check and can only come back yes or no']
    pieces[1]["run_if"] = "no"
    assert handoffs.contract_errors(pieces) == []


def test_a_check_is_answered_by_code_not_by_date_maths():
    shop = Shop()
    assert shop.check_order("61002", "exchange_window_open")["answer"] == "yes"   # 9 days after delivery, 15 allowed
    assert shop.check_order("60455", "refund_window_open")["answer"] == "no"      # 50 days after delivery, 30 allowed
    log = [{"tool": "check_order", "args": {}, "result": {"answer": "yes"}}]
    assert handoffs.outcome_from_tools(log) == "yes"
