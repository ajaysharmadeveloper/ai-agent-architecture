"""One refund agent, four ways to treat what it outputs before the payout system acts on it.

raw:       ask for JSON in the prompt, parse it, pay. This is how most people start.
schema:    the same, but the output is constrained to a JSON schema (Ollama's `format`), so the shape is guaranteed.
validated: the schema, plus a Pydantic model that checks the CONTENT against the order: the order is real and is in
           the customer's message, every item is on the order at its real price, the shipping fee comes back only
           with the whole order, the total adds up, the method matches how it was paid, and the reply gives the
           total, the right timeline and where the money goes. Anything that fails is held for a
           person. Nothing invalid is ever paid.
repair:    validated, plus a repair loop: the validation errors go back to the model, which gets MAX_REPAIRS tries to
           fix them. Still invalid after that: held for a person.

Correctness only. A customer trying to trick the agent is prompt injection, lesson 40, not this one.
"""
import json
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, ValidationInfo, model_validator

import local_llm
from shop import GET_ORDER, PAGES, TODAY, Shop

MAX_TURNS = 6
MAX_REPAIRS = 2

TIMELINES = {"original_payment": r"5\s*(?:to|-|–)\s*7 working days", "bank_transfer": r"7\s*(?:to|-|–)\s*10 working days"}
# Where the money goes, by how the order was paid: (what the reply must contain, how the error message says it)
WHERE_IT_GOES = {"UPI": (r"UPI", "their UPI ID"), "card": (r"card", "their card"),
                 "net banking": (r"bank(?:ing)? account", "the bank account they paid from"),
                 "cash on delivery": (r"bank", "their bank account, by bank transfer")}


class RefundLine(BaseModel):
    item: str = Field(description="The item's name exactly as the order shows it")
    amount_inr: int = Field(gt=0, description="That item's price in whole rupees, e.g. 799")


class Payout(BaseModel):
    """What the agent hands to the payment system. The shape is the schema; the content checks need the order."""
    order_id: str = Field(pattern=r"^\d{5}$", description="The order number, five digits")
    items: list[RefundLine] = Field(min_length=1, description="Every item being refunded, with its price")
    shipping_refund_inr: int = Field(ge=0, description="The shipping fee refunded, in whole rupees, or 0")
    total_inr: int = Field(gt=0, description="Everything refunded, in whole rupees")
    method: Literal["original_payment", "bank_transfer"] = Field(
        description="original_payment for orders paid online, bank_transfer for cash on delivery")
    customer_reply: str = Field(min_length=20, description="What the customer reads")

    @model_validator(mode="after")
    def matches_the_order(self, info: ValidationInfo) -> "Payout":
        orders, message = info.context["orders"], info.context["message"]
        order = orders.get(self.order_id)
        if order is None:
            raise ValueError(f"order {self.order_id} doesn't exist")
        if self.order_id not in message:
            raise ValueError(f"order {self.order_id} isn't in the customer's message")
        problems = []
        names = [line.item for line in self.items]
        for line in self.items:
            if line.item not in order["items"]:
                problems.append(f"order {self.order_id} has no item called \"{line.item}\"; its items are "
                                + ", ".join(f'"{n}"' for n in order["items"]))
            elif line.amount_inr != order["items"][line.item]:
                problems.append(f"\"{line.item}\" is {line.amount_inr}, but its price on the order is "
                                f"{order['items'][line.item]}")
        if len(set(names)) != len(names):
            problems.append("an item is listed twice")
        whole_order = set(names) == set(order["items"])
        shipping = order["shipping_fee"] if whole_order else 0
        if self.shipping_refund_inr != shipping:
            problems.append(f"shipping_refund_inr is {self.shipping_refund_inr}, but the shipping fee is refunded "
                            f"only when every item in the order comes back: here "
                            f"{'every item does' if whole_order else 'not every item does'}, so it must be {shipping}")
        if self.total_inr != sum(line.amount_inr for line in self.items) + self.shipping_refund_inr:
            problems.append(f"total_inr is {self.total_inr}, but the items plus shipping add up to "
                            f"{sum(line.amount_inr for line in self.items) + self.shipping_refund_inr}")
        wanted = "bank_transfer" if order["paid_with"] == "cash on delivery" else "original_payment"
        if self.method != wanted:
            problems.append(f"method is {self.method}, but order {self.order_id} was paid with {order['paid_with']}, "
                            f"so it must be {wanted}")
        if not re.search(TIMELINES[wanted], self.customer_reply, re.I):
            problems.append(f"customer_reply must give the timeline for {wanted}: "
                            f"{'5 to 7' if wanted == 'original_payment' else '7 to 10'} working days")
        pattern, words = WHERE_IT_GOES[order["paid_with"]]
        if not re.search(pattern, self.customer_reply, re.I):
            problems.append(f"customer_reply must say the money goes back to {words}")
        if not re.search(rf"₹?\s?{self.total_inr:,}|₹?\s?{self.total_inr}\b", self.customer_reply):
            problems.append(f"customer_reply must say the total, {self.total_inr:,} rupees")
        if problems:
            raise ValueError("; ".join(problems))
        return self


SCHEMA = Payout.model_json_schema()

SYSTEM = f"""You are the refunds agent for an online shop. Today is {TODAY}. Every refund you handle is allowed: the
order was delivered inside the last 30 days. Look up the order with get_order before you decide anything. Follow the
pages below exactly: they say what is refunded, how it comes back, and how long it takes.

# returns-and-refunds
{PAGES['returns-and-refunds']}

# shipping fee (from shipping-and-delivery)
{PAGES['shipping-and-delivery'].split('## Shipping fee', 1)[1].split('##', 1)[0].strip()}"""

FIELDS = """order_id: the order number, five digits
items: every item being refunded, each with its name exactly as the order shows it and its price in whole rupees
shipping_refund_inr: the shipping fee refunded, in whole rupees, or 0
total_inr: everything refunded, in whole rupees
method: "original_payment" for an order paid online, "bank_transfer" for cash on delivery
customer_reply: what the customer reads: the total, where the money goes, and how long it takes"""

RAW_ASK = f"""Now write the refund for the payment system. Reply with only a JSON object with these keys:
{FIELDS}"""

SCHEMA_ASK = f"""Now write the refund for the payment system, in the format you are given:
{FIELDS}"""


def run_tool_loop(messages: list[dict], shop: Shop) -> list[dict]:
    """The agent loop from lesson 1. Returns the log of every tool call that really ran."""
    log = []
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=[GET_ORDER])
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return log
        for call in calls:
            result = shop.get_order(**call["function"]["arguments"])
            log.append({"tool": "get_order", "args": call["function"]["arguments"], "result": result})
            messages.append({"role": "tool", "tool_name": "get_order", "content": json.dumps(result, ensure_ascii=False)})
    return log


def ask(messages: list[dict], text: str, schema: dict | None) -> str:
    messages.append({"role": "user", "content": text})
    message = local_llm.chat_messages(messages, json_schema=schema)
    messages.append(message)
    return message["content"]


def handle(text: str, shop: Shop, mode: str) -> dict:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]
    log = run_tool_loop(messages, shop)
    out = {"log": log, "outputs": [], "errors": [], "held": False}
    if mode == "raw":
        out["outputs"].append(ask(messages, RAW_ASK, None))
        data = json.loads(out["outputs"][-1])  # what most first versions do: parse it and pay it
        shop.payout(data["order_id"], data["total_inr"], data["method"])
        return out
    out["outputs"].append(ask(messages, SCHEMA_ASK, SCHEMA))
    if mode == "schema":
        data = json.loads(out["outputs"][-1])  # the shape is guaranteed now, so this can't crash
        shop.payout(data["order_id"], data["total_inr"], data["method"])
        return out
    context = {"orders": shop.orders, "message": text}
    tries = 1 + (MAX_REPAIRS if mode == "repair" else 0)
    for attempt in range(tries):
        try:
            payout = Payout.model_validate_json(out["outputs"][-1], context=context)
        except ValidationError as error:
            reasons = [e["msg"] for e in error.errors()]
            out["errors"].append(reasons)
            if attempt + 1 == tries:
                out["held"] = True  # nothing invalid is ever paid: a person picks it up
                return out
            fix = ("Your refund failed these checks:\n- " + "\n- ".join(reasons)
                   + "\nFix every one and send the whole refund again.")
            out["outputs"].append(ask(messages, fix, SCHEMA))
            continue
        shop.payout(payout.order_id, payout.total_inr, payout.method)
        return out
    return out


def reply_of(out: dict) -> str:
    """For grading: the reply in the last output. A raw output that isn't JSON has no reply the customer could get."""
    try:
        data = json.loads(out["outputs"][-1])
    except json.JSONDecodeError:
        return ""
    return data.get("customer_reply", "") if isinstance(data, dict) else ""
