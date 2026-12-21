"""Three ways to split one refund between a model and plain code.

A refund has five steps: find the order, work out which items the customer is returning, check the refund window,
add up the total, and pick the method and the reply.

all_model: the model does all five. It looks up the order with a tool and writes the whole answer in a schema
           (lesson 27), so the shape is fixed and everything inside it is the model's work.
all_code:  code does all five. The order number comes from a regular expression, the items from keywords, the rest
           from the shop's rules. No model at all.
split:     code finds and looks up the order, checks the window, adds up the total, and picks the method and the
           reply. The model does only the one step that needs language: which items the customer means. Its answer
           can only name items that are really on the order (the schema lists them).
"""
import json

import local_llm
from shop import (GET_ORDER, ORDERS, PAGES, TODAY, get_order, method_for, order_ids_in, refund_total,
                  refund_window_open, reply_for)

MAX_TURNS = 6


# ---------- all_model ----------

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["refund", "decline"]},
        "order_id": {"type": "string"},
        "items": {"type": "array", "items": {"type": "string"}},
        "total_inr": {"type": "integer"},
        "method": {"type": "string", "enum": ["original_payment", "bank_transfer", "none"]},
        "customer_reply": {"type": "string"},
    },
    "required": ["decision", "order_id", "items", "total_inr", "method", "customer_reply"],
}

SYSTEM = f"""You are the refunds agent for an online shop. Today is {TODAY}. Look up every order the customer mentions
with get_order. Then decide: refund or decline. Follow the pages below exactly.

# returns-and-refunds
{PAGES['returns-and-refunds']}

# shipping fee (from shipping-and-delivery)
{PAGES['shipping-and-delivery'].split('## Shipping fee', 1)[1].split('##', 1)[0].strip()}"""

ASK = """Now give your answer in the format you are given:
decision: "refund" or "decline"
order_id: the order being refunded or declined
items: the names of the items being refunded, exactly as the order shows them (empty if declined)
total_inr: everything refunded, in whole rupees, shipping included when it applies (0 if declined)
method: "original_payment" for an order paid online, "bank_transfer" for cash on delivery, "none" if declined
customer_reply: what the customer reads"""


def all_model(text: str) -> dict:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=[GET_ORDER])
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            break
        for call in calls:
            result = get_order(**call["function"]["arguments"])
            messages.append({"role": "tool", "tool_name": "get_order", "content": json.dumps(result, ensure_ascii=False)})
    messages.append({"role": "user", "content": ASK})
    answer = json.loads(local_llm.chat_messages(messages, json_schema=ANSWER_SCHEMA)["content"])
    method = None if answer["method"] == "none" else answer["method"]
    return {"decision": answer["decision"], "order_id": answer["order_id"], "items": answer["items"],
            "total": answer["total_inr"], "method": method, "reply": answer["customer_reply"]}


# ---------- the shared, deterministic part ----------

def decide(order_id: str, items: list[str]) -> dict:
    """Everything after "which order, which items" is the shop's rules, so it's code."""
    if not refund_window_open(order_id):
        return {"decision": "decline", "order_id": order_id, "items": [], "total": 0, "method": None,
                "reply": reply_for(order_id, items)}
    return {"decision": "refund", "order_id": order_id, "items": items, "total": refund_total(order_id, items),
            "method": method_for(order_id), "reply": reply_for(order_id, items)}


# ---------- all_code ----------

KINDS = ("headphone", "shoe", "bottle", "brush")


def kind(item: str) -> str:
    return next(k for k in KINDS if k in item.lower())


def all_code(text: str) -> dict:
    """Keywords stand in for reading. An item counts as mentioned if its kind of thing is in the message."""
    found = order_ids_in(text)
    mentioned = {o: [i for i in ORDERS[o]["items"] if kind(i) in text.lower()] for o in found}
    order_id = next((o for o in found if mentioned[o]), found[0])
    return decide(order_id, mentioned[order_id] or list(ORDERS[order_id]["items"]))


# ---------- split ----------

PICK = """A customer wrote to an online shop about a refund. Below are the orders they mentioned, with their items.
Say which order and which of its items the customer wants to return. Only the items they want back, not the ones they
want to keep. If they want the whole order back, list every item in it."""


def split(text: str) -> dict:
    found = order_ids_in(text)
    orders = {o: list(ORDERS[o]["items"]) for o in found}
    schema = {"type": "object",
              "properties": {"order_id": {"type": "string", "enum": found},
                             "items": {"type": "array", "items": {"type": "string",
                                                                  "enum": sorted({i for its in orders.values() for i in its})}}},
              "required": ["order_id", "items"]}
    listing = "\n".join(f"- order {o}: " + "; ".join(its) for o, its in orders.items())
    messages = [{"role": "system", "content": PICK},
                {"role": "user", "content": f"Customer's message:\n{text}\n\nOrders:\n{listing}"}]
    pick = json.loads(local_llm.chat_messages(messages, json_schema=schema)["content"])
    items = [i for i in ORDERS[pick["order_id"]]["items"] if i in pick["items"]]  # code keeps only items on that order
    return decide(pick["order_id"], items)


DESIGNS = {"all_model": all_model, "all_code": all_code, "split": split}
