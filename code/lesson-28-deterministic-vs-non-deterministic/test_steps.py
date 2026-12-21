"""Offline checks, no model needed:  python -m pytest -q
The shop's rules as code, the keyword design, and a stand-in for the model's one step in the split design."""
import json

import local_llm
import steps
from messages import MESSAGES
from shop import ORDERS, method_for, order_ids_in, refund_total, refund_window_open, reply_for

BY_ID = {m["id"]: m for m in MESSAGES}


def test_the_rules_give_the_right_answer_for_every_message_once_the_items_are_known():
    """If the model only says which items, code gets every refund right."""
    items = {"S1": None, "S2": ["Bottle cleaning brush"], "S3": None, "S4": None, "S5": None,
             "S6": ["Steel water bottle, 750 ml"], "S7": None, "S8": None}
    for mid, m in BY_ID.items():
        order = m["right"][1]
        out = steps.decide(order, items[mid] or list(ORDERS[order]["items"]))
        assert (out["decision"], out["order_id"], out["total"], out["method"]) == m["right"], mid


def test_shipping_comes_back_only_with_the_whole_order():
    assert refund_total("62115", ["Steel water bottle, 750 ml", "Bottle cleaning brush"]) == 1007
    assert refund_total("62115", ["Bottle cleaning brush"]) == 149
    assert refund_total("61610", ["Steel water bottle, 750 ml"]) == 858


def test_the_window_is_date_maths_in_code():
    assert not refund_window_open("60455") and not refund_window_open("59870")
    assert refund_window_open("58213") and method_for("61002") == "bank_transfer"


def test_the_reply_is_built_from_the_numbers():
    assert "₹149" in reply_for("62115", ["Bottle cleaning brush"]) and "5 to 7" in reply_for("62115", ["Bottle cleaning brush"])


def test_order_numbers_come_from_a_regular_expression():
    assert order_ids_in(BY_ID["S7"]["text"]) == ["58213", "61610"]


def test_keywords_cant_read_keep_the_bottle():
    """all_code sees "brush" and "bottle" and refunds both. Reading which one she's keeping needs language."""
    out = steps.all_code(BY_ID["S2"]["text"])
    assert out["total"] == 1007 and BY_ID["S2"]["right"][2] == 149


def test_split_asks_the_model_only_for_order_and_items_and_does_the_rest_in_code(monkeypatch):
    seen = []

    def fake(messages, tools=None, json_schema=None):
        seen.append(json_schema)
        return {"role": "assistant", "content": json.dumps({"order_id": "62115", "items": ["Bottle cleaning brush"]})}
    monkeypatch.setattr(local_llm, "chat_messages", fake)
    out = steps.split(BY_ID["S2"]["text"])
    assert out["total"] == 149 and len(seen) == 1
    assert seen[0]["properties"]["order_id"]["enum"] == ["62115"]  # it can only name an order the customer wrote
    assert "total_inr" not in seen[0]["properties"]                  # the model never writes a number


def test_split_drops_an_item_that_isnt_on_the_chosen_order(monkeypatch):
    def fake(messages, tools=None, json_schema=None):
        return {"role": "assistant", "content": json.dumps({"order_id": "61610",
                                                            "items": ["AX-220 wireless headphones", "Steel water bottle, 750 ml"]})}
    monkeypatch.setattr(local_llm, "chat_messages", fake)
    assert steps.split(BY_ID["S7"]["text"])["total"] == 858
