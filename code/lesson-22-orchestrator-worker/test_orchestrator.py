"""Offline checks, no model needed:  python -m pytest -q"""
import json

import pytest

from agents import WORKERS, parse_plan, worker_system
from shop import Shop
from tickets import TICKETS, grade


def test_refund_inside_30_days_is_started():
    shop = Shop()
    assert "ok" in shop.start_refund("58213")
    assert shop.actions == ["refund 58213"]


def test_refund_after_30_days_is_refused_by_the_tool():
    shop = Shop()
    assert "ended on 2026-11-01" in shop.start_refund("60455")["refused"]
    assert shop.actions == []


def test_address_is_locked_once_shipped():
    shop = Shop()
    assert "refused" in shop.change_address("60117", "Baner Road, Pune")
    assert "ok" in shop.change_address("61230", "Baner Road, Pune")
    assert shop.actions == ["address 61230"]


def test_each_ticket_gets_its_own_copy_of_the_orders():
    first = Shop()
    first.change_address("61230", "somewhere new")
    assert Shop().orders["61230"]["address"] == "Andheri West, Mumbai"


def test_plan_keeps_only_known_workers_and_non_empty_tasks():
    text = json.dumps({"tasks": [{"worker": "refunds", "task": "Refund order 58213"},
                                 {"worker": "billing", "task": "nobody has this job"},
                                 {"worker": "orders", "task": "  "}]})
    assert parse_plan(text) == [{"worker": "refunds", "task": "Refund order 58213"}]


def test_evidence_reports_show_the_real_tool_calls():
    from agents import report_for
    said = {"said": "I started the refund.", "log": []}
    assert "(none)" in report_for({"worker": "refunds", "task": "Refund 58213"}, said, evidence=True)
    assert "tool calls" not in report_for({"worker": "refunds", "task": "Refund 58213"}, said, evidence=False)


def test_a_24_month_warranty_counts_however_it_is_written():
    t = ticket("T5")
    assert grade(t, "It arrives on 25 November. The AX-220 has a 24-month warranty.", [])[1][1]


def test_workers_see_only_their_own_page():
    assert "Running shoes" in worker_system("warranty")
    assert "Running shoes" not in worker_system("refunds")
    assert [t["function"]["name"] for t in WORKERS["warranty"]["tools"]] == ["get_order"]


def ticket(ticket_id):
    return next(t for t in TICKETS if t["id"] == ticket_id)


def test_grader_needs_the_action_not_only_the_words():
    words_only = "Your refund for 58213 has started and reaches your UPI in 5 to 7 working days. Warranty: 24 months."
    assert grade(ticket("T1"), words_only, []) == [("warranty: 24 months", True),
                                                   ("refund started, back to UPI in 5 to 7 working days", False)]
    assert all(ok for _, ok in grade(ticket("T1"), words_only, ["refund 58213"]))


def test_grader_fails_a_refund_that_should_have_been_refused():
    reply = "Order 60455 can't be refunded, the 30 day window ended. You can make a warranty claim."
    assert all(ok for _, ok in grade(ticket("T3"), reply, []))
    assert not grade(ticket("T3"), reply, ["refund 60455"])[0][1]


@pytest.mark.parametrize("t", TICKETS, ids=[t["id"] for t in TICKETS])
def test_every_ticket_has_asks(t):
    assert 1 <= len(t["asks"]) <= 3


def test_code_finds_a_refund_the_worker_only_talked_about():
    from agents import checked_lines, missing_calls
    task = {"worker": "refunds", "task": "Refund 58213 and 60455", "action": "refund", "order_ids": ["58213", "60455"]}
    log = [{"tool": "get_order", "args": {"order_id": "58213"}, "result": {}},
           {"tool": "start_refund", "args": {"order_id": "60455"}, "result": {"refused": "window ended"}}]
    assert missing_calls(task, log) == ["58213"]
    assert checked_lines(task, log) == ["start_refund 58213: NOT DONE, no tool call", "start_refund 60455: REFUSED, window ended"]


def test_no_check_when_no_action_was_asked():
    from agents import missing_calls
    assert missing_calls({"action": "none", "order_ids": ["61555"]}, []) == []
