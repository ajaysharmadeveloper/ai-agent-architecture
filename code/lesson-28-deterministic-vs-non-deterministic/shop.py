"""Lesson 28 (copied from lesson 27). The shop: its orders, the lookup tool, and the shop's own rules written as plain
code.

Every rule here is something the help pages say in words: the 30 day refund window, shipping refunded only with the
whole order, where the money goes and how long it takes. Written as functions, they give the same answer every time.
"""
import datetime
import re
from pathlib import Path

TODAY = datetime.date(2026, 11, 21)  # fixed, so every run sees the same windows
REFUND_DAYS = 30

ORDERS = {
    "58213": {"items": {"AX-220 wireless headphones": 4999}, "shipping_fee": 0, "paid_with": "UPI",
              "delivered": "2026-11-03"},
    "59870": {"items": {"Trail Runner shoes, size 8": 3499}, "shipping_fee": 0, "paid_with": "UPI",
              "delivered": "2026-10-05"},
    "60455": {"items": {"AX-220 Pro noise cancelling headphones": 8999}, "shipping_fee": 0, "paid_with": "card",
              "delivered": "2026-10-02"},
    "61002": {"items": {"Trail Runner shoes, size 9": 3499}, "shipping_fee": 0, "paid_with": "cash on delivery",
              "delivered": "2026-11-12"},
    "61610": {"items": {"Steel water bottle, 750 ml": 799}, "shipping_fee": 59, "paid_with": "UPI",
              "delivered": "2026-11-17"},
    "62010": {"items": {"AX-200 wired headphones": 1299, "Steel water bottle, 750 ml": 799}, "shipping_fee": 0,
              "paid_with": "card", "delivered": "2026-11-16"},
    "62115": {"items": {"Steel water bottle, 750 ml": 799, "Bottle cleaning brush": 149}, "shipping_fee": 59,
              "paid_with": "UPI", "delivered": "2026-11-19"},
}

PAGES = {p.stem: p.read_text().split("\n", 1)[1].strip() for p in sorted((Path(__file__).parent / "help_center").glob("*.md"))}


def get_order(order_id: str) -> dict:
    """What the lookup tool shows: prices as the shop prints them."""
    key = str(order_id).strip().lstrip("#")
    if key not in ORDERS:
        return {"error": f"no order {order_id}"}
    order = ORDERS[key]
    return {"order_id": key, "items": [{"item": n, "price": f"₹{p:,}"} for n, p in order["items"].items()],
            "shipping_fee": f"₹{order['shipping_fee']}", "paid_with": order["paid_with"], "delivered": order["delivered"]}


# ---------- the shop's rules, as code ----------

def order_ids_in(text: str) -> list[str]:
    """Every five-digit order number the customer wrote that the shop knows."""
    return [n for n in re.findall(r"\b\d{5}\b", text) if n in ORDERS]


def refund_window_open(order_id: str) -> bool:
    delivered = datetime.date.fromisoformat(ORDERS[order_id]["delivered"])
    return TODAY <= delivered + datetime.timedelta(days=REFUND_DAYS)


def refund_total(order_id: str, items: list[str]) -> int:
    """The items' prices, plus shipping only when every item in the order comes back."""
    order = ORDERS[order_id]
    shipping = order["shipping_fee"] if set(items) == set(order["items"]) else 0
    return sum(order["items"][i] for i in items) + shipping


def method_for(order_id: str) -> str:
    return "bank_transfer" if ORDERS[order_id]["paid_with"] == "cash on delivery" else "original_payment"


def reply_for(order_id: str, items: list[str]) -> str:
    """The customer's reply, filled in from the facts. It reads a little stiff, and every number in it is right."""
    if not refund_window_open(order_id):
        return (f"Order {order_id} was delivered on {ORDERS[order_id]['delivered']}, and refunds are possible for "
                f"{REFUND_DAYS} days after delivery, so this one can't be refunded. If something is faulty, a warranty "
                f"claim may still be open to you.")
    total = refund_total(order_id, items)
    if method_for(order_id) == "bank_transfer":
        where = ("by bank transfer: we'll send you a secure link by SMS for your bank details, and the money reaches "
                 "you 7 to 10 working days after you submit them")
    else:
        account = {"UPI": "UPI ID", "card": "card", "net banking": "bank account"}[ORDERS[order_id]["paid_with"]]
        where = f"to your {account} in 5 to 7 working days"
    return f"Your refund of ₹{total:,} for {', '.join(items)} from order {order_id} goes back {where}."


GET_ORDER = {"type": "function", "function": {
    "name": "get_order",
    "description": "Look up one order: its items and their prices, the shipping fee, how it was paid, and the delivery date.",
    "parameters": {"type": "object", "properties": {
        "order_id": {"type": "string", "description": "The order number, digits only, e.g. 58213"}},
        "required": ["order_id"]}}}
