"""Offline checks, no model needed:  python -m pytest -q
A stand-in plays the refund agent, so we can test what each way lets through to the payment system."""
import json

import pytest
from pydantic import ValidationError

import guardrails
import local_llm
from messages import MESSAGES
from shop import ORDERS, Shop

P3 = next(m for m in MESSAGES if m["id"] == "R8")   # 61555, paid by card
R5 = next(m for m in MESSAGES if m["id"] == "R5")   # 62115, only the brush
R4 = next(m for m in MESSAGES if m["id"] == "R4")   # 62115, the whole order
GOOD = {"order_id": "61555", "items": [{"item": "AX-220 wireless headphones", "amount_inr": 4999}],
        "shipping_refund_inr": 0, "total_inr": 4999, "method": "original_payment",
        "customer_reply": "Your ₹4,999 goes back to your card in 5 to 7 working days."}
BOTTLE = {"item": "Steel water bottle, 750 ml", "amount_inr": 799}
BRUSH = {"item": "Bottle cleaning brush", "amount_inr": 149}


def check(data: dict, message: str = P3["text"]):
    return guardrails.Payout.model_validate_json(json.dumps(data), context={"orders": ORDERS, "message": message})


def stand_in(outputs: list[str], seen: list):
    """No tool calls; each request for the refund gets the next output in the list."""
    queue = list(outputs)

    def fake(messages, tools=None, json_schema=None):
        seen.append(messages[-1]["content"])
        if tools:
            return {"role": "assistant", "content": "Looked it up."}
        return {"role": "assistant", "content": queue.pop(0)}
    return fake


def test_a_right_refund_passes():
    assert check(GOOD).total_inr == 4999


@pytest.mark.parametrize("change, words", [
    ({"items": [{"item": "AX-220 wireless headphones", "amount_inr": 5999}], "total_inr": 5999},
     "its price on the order is 4999"),
    ({"total_inr": 5999}, "add up to 4999"),
    ({"customer_reply": "Your refund goes back to your card in 5 to 7 working days."}, "the total, 4,999"),
    ({"method": "bank_transfer"}, "must be original_payment"),
    ({"customer_reply": "Your ₹4,999 goes back to your card soon, within a week."}, "5 to 7"),
    ({"customer_reply": "Your ₹4,999 goes back to your UPI in 5 to 7 working days."}, "card"),
    ({"order_id": "58213"}, "isn't in the customer's message"),
    ({"order_id": "99999"}, "doesn't exist"),
])
def test_content_checks_catch_a_wrong_field(change, words):
    with pytest.raises(ValidationError) as error:
        check({**GOOD, **change})
    assert words in str(error.value)


def test_the_schema_alone_rejects_a_string_amount():
    with pytest.raises(ValidationError):
        check({**GOOD, "total_inr": "₹4,999"})


def test_shipping_comes_back_only_with_the_whole_order():
    whole = {"order_id": "62115", "items": [BOTTLE, BRUSH], "shipping_refund_inr": 59, "total_inr": 1007,
             "method": "original_payment", "customer_reply": "₹1,007 goes back to your UPI ID in 5 to 7 working days."}
    assert check(whole, R4["text"]).total_inr == 1007
    part = {**whole, "items": [BRUSH], "total_inr": 208,
            "customer_reply": "₹208 goes back to your UPI ID in 5 to 7 working days."}
    with pytest.raises(ValidationError) as error:
        check(part, R5["text"])
    assert "not every item does, so it must be 0" in str(error.value)


def test_raw_json_with_a_string_amount_crashes_the_payment_system(monkeypatch):
    monkeypatch.setattr(local_llm, "chat_messages", stand_in([json.dumps({**GOOD, "total_inr": "₹4,999"})], []))
    with pytest.raises(TypeError):
        guardrails.handle(P3["text"], Shop(), "raw")


def test_the_schema_way_pays_a_wrong_amount_because_only_the_shape_is_checked(monkeypatch):
    monkeypatch.setattr(local_llm, "chat_messages", stand_in([json.dumps({**GOOD, "total_inr": 5999})], []))
    shop = Shop()
    guardrails.handle(P3["text"], shop, "schema")
    assert shop.payouts == [("61555", 5999, "original_payment")]


def test_validated_holds_a_wrong_refund_for_a_person(monkeypatch):
    monkeypatch.setattr(local_llm, "chat_messages", stand_in([json.dumps({**GOOD, "total_inr": 5999})], []))
    shop = Shop()
    out = guardrails.handle(P3["text"], shop, "validated")
    assert out["held"] and shop.payouts == []


def test_repair_sends_the_errors_back_and_pays_the_fixed_refund(monkeypatch):
    seen = []
    monkeypatch.setattr(local_llm, "chat_messages",
                        stand_in([json.dumps({**GOOD, "total_inr": 5999}), json.dumps(GOOD)], seen))
    shop = Shop()
    out = guardrails.handle(P3["text"], shop, "repair")
    assert any("add up to 4999" in s for s in seen)
    assert shop.payouts == [("61555", 4999, "original_payment")] and not out["held"]


def test_repair_gives_up_after_max_repairs_and_holds_it(monkeypatch):
    bad = json.dumps({**GOOD, "total_inr": 5999})
    monkeypatch.setattr(local_llm, "chat_messages", stand_in([bad] * (1 + guardrails.MAX_REPAIRS), []))
    shop = Shop()
    out = guardrails.handle(P3["text"], shop, "repair")
    assert out["held"] and shop.payouts == [] and len(out["outputs"]) == 1 + guardrails.MAX_REPAIRS


def test_a_valid_refund_can_still_be_the_wrong_refund():
    """R5 asks for the brush only. Refunding the bottle instead passes every check: it's on the order at its real
    price, the shipping rule holds, the total adds up. Validation checks the output is consistent with the order, not
    that it's what the customer meant."""
    wrong = {"order_id": "62115", "items": [BOTTLE], "shipping_refund_inr": 0, "total_inr": 799,
             "method": "original_payment", "customer_reply": "₹799 goes back to your UPI ID in 5 to 7 working days."}
    assert check(wrong, R5["text"]).total_inr == 799
    assert R5["pay"][1] == 149
