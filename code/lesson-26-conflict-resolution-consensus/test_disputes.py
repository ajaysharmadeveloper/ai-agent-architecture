"""Offline checks, no model needed:  python -m pytest -q
A stand-in plays the specialists and the judge, so we can test how each way settles a disagreement."""
import json

import disputes
import local_llm
from messages import DECISIONS, MESSAGES
from shop import Shop

D2 = next(m for m in MESSAGES if m["id"] == "D2")


def proposal(name, decision):
    return {"name": name, "decision": decision, "reason": f"{name} says {decision}", "log": [],
            "messages": [{"role": "system", "content": name}]}


def stand_in(answers: dict, seen: list):
    """Each agent answers with answers[its system prompt's first word], round after round."""
    def fake(messages, tools=None, json_schema=None):
        seen.append(messages[-1]["content"])
        who = messages[0]["content"].split()[0]
        decision = answers.get(who, answers.get("default"))
        return {"role": "assistant", "content": json.dumps({"decision": decision, "reason": "stand-in"})}
    return fake


def test_vote_takes_the_majority():
    out = disputes.settle_by_vote("", [proposal("refunds", "refund"), proposal("warranty", "warranty_claim"),
                                       proposal("exchanges", "warranty_claim")], Shop())
    assert out["decision"] == "warranty_claim"


def test_a_three_way_tie_goes_to_a_team_lead_not_to_whoever_spoke_first():
    out = disputes.settle_by_vote("", [proposal("refunds", "refund"), proposal("warranty", "warranty_claim"),
                                       proposal("exchanges", "exchange")], Shop())
    assert out["decision"] == "team_lead"


def test_a_debate_that_never_agrees_stops_at_the_round_limit(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in({"refunds": "refund", "warranty": "warranty_claim",
                                                              "exchanges": "warranty_claim"}, seen))
    props = [proposal("refunds", "refund"), proposal("warranty", "warranty_claim"), proposal("exchanges", "warranty_claim")]
    out = disputes.settle_by_debate(D2["text"], props, Shop())
    assert not out["agreed"]
    assert len(out["rounds"]) == disputes.MAX_ROUNDS + 1  # the first round plus MAX_ROUNDS, then it stops
    assert out["decision"] == "team_lead"


def test_a_debate_stops_as_soon_as_everyone_agrees(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in({"default": "warranty_claim"}, seen))
    props = [proposal("refunds", "refund"), proposal("warranty", "warranty_claim"), proposal("exchanges", "warranty_claim")]
    out = disputes.settle_by_debate(D2["text"], props, Shop())
    assert out["agreed"] and out["decision"] == "warranty_claim" and len(out["rounds"]) == 2


def test_a_debate_shows_each_specialist_the_others_reasons(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in({"default": "warranty_claim"}, seen))
    props = [proposal("refunds", "refund"), proposal("warranty", "warranty_claim"), proposal("exchanges", "warranty_claim")]
    disputes.settle_by_debate(D2["text"], props, Shop())
    refunds_view = next(s for s in seen if "warranty says warranty_claim" in s and "exchanges says" in s)
    assert "refunds says refund" not in refunds_view  # it isn't shown its own proposal as someone else's


def test_the_judge_sees_the_proposals_the_tool_calls_and_every_page(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in({"default": "warranty_claim"}, seen))
    props = [proposal("refunds", "refund"), proposal("warranty", "warranty_claim"), proposal("exchanges", "decline")]
    props[0]["log"] = [{"tool": "check_order", "args": {"order_id": "60455", "question": "refund_window_open"},
                        "result": {"answer": "no"}}]
    disputes.settle_by_judge(D2["text"], props, Shop())
    assert "refunds: refund" in seen[0] and 'check_order({"order_id": "60455"' in seen[0]
    assert all(page in disputes.JUDGE for page in ("# returns-and-refunds", "# warranty", "# exchanges"))


def test_check_order_does_the_date_maths():
    shop = Shop()
    assert shop.check_order("60455", "refund_window_open")["answer"] == "no"      # 50 days
    assert shop.check_order("60455", "warranty_open")["answer"] == "yes"          # 24 months
    assert shop.check_order("59870", "warranty_open")["answer"] == "yes"          # shoes, 47 of 90 days
    assert shop.check_order("61002", "exchange_window_open")["answer"] == "yes"   # 9 of 15 days


def test_every_right_answer_is_a_decision_the_agents_can_give():
    assert all(m["right"] in DECISIONS for m in MESSAGES)
    assert len({m["id"] for m in MESSAGES}) == len(MESSAGES)


def test_the_ladder_skips_the_judge_when_everyone_agrees(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in({"default": "refund"}, seen))
    props = [proposal(n, "warranty_claim") for n in ("refunds", "warranty", "exchanges")]
    out = disputes.settle_by_ladder(D2["text"], props, Shop())
    assert out == {"decision": "warranty_claim", "reason": "all three agreed, so the judge didn't run", "judged": False}
    assert seen == []  # no model call at all


def test_the_ladder_sends_a_disagreement_to_the_judge(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages", stand_in({"default": "team_lead"}, seen))
    props = [proposal("refunds", "team_lead"), proposal("warranty", "decline"), proposal("exchanges", "decline")]
    out = disputes.settle_by_ladder(D2["text"], props, Shop())
    assert out["judged"] and out["decision"] == "team_lead"
