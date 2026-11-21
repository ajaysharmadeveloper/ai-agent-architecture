"""Offline checks, no model needed:  python -m pytest -q"""
from shop import Shop
from tickets import TICKETS
from topologies import SPECIALISTS, TEAMS, handoffs, peer_system, ping_pongs, specialist_system, transfer_tool


def test_every_specialist_is_in_exactly_one_team():
    members = [m for team in TEAMS.values() for m in team["members"]]
    assert sorted(members) == sorted(SPECIALISTS)


def test_peer_specialists_are_told_to_hand_off_and_to_reply():
    text = peer_system("refunds")
    assert "transfer tool" in text and "write\nthe reply" not in text and "write the reply" in text.replace("\n", " ")
    assert "Report back" not in text
    assert "Report back" in specialist_system("refunds")


def test_transfer_tools_are_named_like_handoffs():
    assert transfer_tool("warranty")["function"]["name"] == "transfer_to_warranty"


def test_counting_handoffs_and_ping_pongs():
    trace = ["front_desk -> refunds", "refunds -> warranty", "warranty -> refunds", "refunds replied"]
    assert handoffs(trace) == 3
    assert ping_pongs(trace) == 1


def test_no_ping_pong_on_a_straight_line():
    assert ping_pongs(["front_desk -> orders", "orders -> refunds", "refunds replied"]) == 0


def test_fourteen_tickets_ten_with_several_asks():
    assert len(TICKETS) == 14
    assert sum(len(t["asks"]) > 1 for t in TICKETS) == 10


def test_tools_still_enforce_the_rules():
    assert "refused" in Shop().start_refund("60455")


def test_code_checks_requested_actions_against_the_log():
    from topologies import checked_lines, missing_calls
    task = {"member": "refunds", "task": "Refund 58213", "action": "refund", "order_ids": ["58213"]}
    assert missing_calls(task, []) == ["58213"]
    assert checked_lines(task, []) == ["start_refund 58213: NOT DONE, no tool call"]


def test_specialists_are_told_not_to_claim_actions():
    assert "Never say you did something unless a tool did it" in specialist_system("refunds")
    assert "Never say you did something unless a tool did it" in peer_system("refunds")
