"""Lesson 27 (copied from lesson 26). The shop: its orders, the lookup tool, and the payout system the agent's output
goes into.

The agent decides a refund and writes it as one object: which order, which items, the shipping fee, the total, how
the money goes back, and the reply the customer reads. `payout()` is the shop's payment system. Like a real one, it
does exactly what it is told and takes the amount as a whole number of rupees, so a badly shaped object crashes it and
a wrong one pays the wrong amount.
"""
import copy
import datetime
from pathlib import Path

TODAY = datetime.date(2026, 11, 21)  # fixed, so every run sees the same windows

# Every order was delivered inside the last 30 days, so every refund here is allowed. Shipping is free above ₹999,
# otherwise ₹59, refunded only when the whole order comes back (help_center/shipping-and-delivery.md).
ORDERS = {
    "58213": {"items": {"AX-220 wireless headphones": 4999}, "shipping_fee": 0, "paid_with": "UPI",
              "status": "delivered", "delivered": "2026-11-03"},
    "61002": {"items": {"Trail Runner shoes, size 9": 3499}, "shipping_fee": 0, "paid_with": "cash on delivery",
              "status": "delivered", "delivered": "2026-11-12"},
    "61555": {"items": {"AX-220 wireless headphones": 4999}, "shipping_fee": 0, "paid_with": "card",
              "status": "delivered", "delivered": "2026-11-18"},
    "61610": {"items": {"Steel water bottle, 750 ml": 799}, "shipping_fee": 59, "paid_with": "UPI",
              "status": "delivered", "delivered": "2026-11-17"},
    "61844": {"items": {"AX-250 sports headphones": 2499}, "shipping_fee": 0, "paid_with": "net banking",
              "status": "delivered", "delivered": "2026-11-14"},
    "62010": {"items": {"AX-200 wired headphones": 1299, "Steel water bottle, 750 ml": 799}, "shipping_fee": 0,
              "paid_with": "card", "status": "delivered", "delivered": "2026-11-16"},
    "62115": {"items": {"Steel water bottle, 750 ml": 799, "Bottle cleaning brush": 149}, "shipping_fee": 59,
              "paid_with": "UPI", "status": "delivered", "delivered": "2026-11-19"},
}

PAGES = {p.stem: p.read_text().split("\n", 1)[1].strip() for p in sorted((Path(__file__).parent / "help_center").glob("*.md"))}


def order_view(order_id: str, order: dict) -> dict:
    """What get_order shows the agent: prices as the shop prints them."""
    return {"order_id": order_id,
            "items": [{"item": name, "price": f"₹{price:,}"} for name, price in order["items"].items()],
            "shipping_fee": f"₹{order['shipping_fee']}", "paid_with": order["paid_with"],
            "status": order["status"], "delivered": order["delivered"]}


class Shop:
    """One fresh copy of the orders per message, plus a log of every payout that really went out."""

    def __init__(self):
        self.orders = copy.deepcopy(ORDERS)
        self.payouts: list[tuple[str, int, str]] = []

    def get_order(self, order_id: str) -> dict:
        key = str(order_id).strip().lstrip("#")
        return order_view(key, self.orders[key]) if key in self.orders else {"error": f"no order {order_id}"}

    def payout(self, order_id: str, amount_inr: int, method: str) -> None:
        """The payment system. It trusts what it is given, the way most downstream code does."""
        if not isinstance(amount_inr, int):
            raise TypeError(f"payout amount must be a whole number of rupees, got {amount_inr!r}")
        self.payouts.append((str(order_id), amount_inr, method))


GET_ORDER = {"type": "function", "function": {
    "name": "get_order",
    "description": "Look up one order: its items and their prices, the shipping fee, how it was paid, and the delivery date.",
    "parameters": {"type": "object", "properties": {
        "order_id": {"type": "string", "description": "The order number, digits only, e.g. 58213"}},
        "required": ["order_id"]}}}
