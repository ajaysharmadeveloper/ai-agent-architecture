"""Offline checks, no model needed:  python -m pytest -q
A tiny stand-in plays every agent, so we can test what each version lets an agent READ."""
import local_llm
import pipeline
from shop import Shop
from tickets import TICKETS, survived


def stand_in(echo_first_line_only: bool):
    """Each agent writes back the first line of what it read (a lossy summary) or all of it."""
    def fake(messages, tools=None, json_schema=None):
        read = messages[1]["content"]
        return {"role": "assistant", "content": read.splitlines()[0] if echo_first_line_only else read}
    return fake


def ticket(ticket_id):
    return next(t for t in TICKETS if t["id"] == ticket_id)


def test_message_passing_loses_what_a_note_leaves_out(monkeypatch):
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(echo_first_line_only=True))
    out = pipeline.run(ticket("D")["text"], Shop(), "message_passing")
    phone = ticket("D")["details"][2]
    assert survived(phone, out["inputs"][0])
    assert not survived(phone, out["inputs"][1])


def test_shared_append_keeps_the_customer_message_for_every_agent(monkeypatch):
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(echo_first_line_only=True))
    out = pipeline.run(ticket("D")["text"], Shop(), "shared_append")
    phone = ticket("D")["details"][2]
    assert all(survived(phone, given) for given in out["inputs"])
    assert all(f"## {name}" in out["inputs"][-1] for name in ("intake", "investigator", "resolver"))


def test_shared_rewrite_is_only_as_good_as_each_rewrite(monkeypatch):
    monkeypatch.setattr(local_llm, "chat_messages", stand_in(echo_first_line_only=True))
    out = pipeline.run(ticket("A")["text"], Shop(), "shared_rewrite")
    assert not any(survived(d, out["inputs"][-1]) for d in ticket("A")["details"][1:])


def test_writer_is_told_to_reply_to_the_customer():
    assert "Reply with only the message to the customer" in pipeline.system_for(pipeline.STAGES[-1], "shared_append")
    assert "handoff note" in pipeline.system_for(pipeline.STAGES[0], "message_passing")


def test_only_the_resolver_can_act():
    acting = [s["name"] for s in pipeline.STAGES if any(t["function"]["name"] != "get_order" for t in s["tools"])]
    assert acting == ["resolver"]


def test_final_checks_read_actions_too():
    refund_c = ticket("C")["details"][0]
    assert not refund_c["final"]("Your refund has started.", [])
    assert refund_c["final"]("Your refund has started.", ["refund 58213"])


def test_an_unknown_tool_argument_goes_back_as_an_error():
    shop = Shop()
    out = shop.call("change_address", {"order_id": "61230", "new_address": "4 MG Road", "courier_contact_number": "98200 11223"})
    assert "doesn't take courier_contact_number" in out["error"]
    assert shop.actions == []
