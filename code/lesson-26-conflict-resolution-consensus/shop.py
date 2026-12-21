"""Lesson 26 (copied from lesson 25). The shop: its orders, the two tools a specialist can call, and the help pages.

This lesson is about deciding, not doing: every agent proposes what the shop should do for the customer, and the
designs differ only in how a disagreement gets settled. So the only tools are a lookup and a check that does the
date maths in code (lesson 25), which keeps the facts out of the argument.
"""
import copy
import datetime
import inspect
from pathlib import Path

TODAY = datetime.date(2026, 11, 21)  # fixed, so every run sees the same windows

ORDERS = {
    "58213": {"item": "AX-220 wireless headphones", "price": "₹4,999", "paid_with": "UPI",
              "status": "delivered", "delivered": "2026-11-03", "address": "Kothrud, Pune"},
    "59870": {"item": "Trail Runner shoes, size 8", "price": "₹3,499", "paid_with": "UPI",
              "status": "delivered", "delivered": "2026-10-05", "address": "Vashi, Navi Mumbai"},
    "60455": {"item": "AX-220 Pro noise cancelling headphones", "price": "₹8,999", "paid_with": "card",
              "status": "delivered", "delivered": "2026-10-02", "address": "Indiranagar, Bengaluru"},
    "61002": {"item": "Trail Runner shoes, size 9", "price": "₹3,499", "paid_with": "cash on delivery",
              "status": "delivered", "delivered": "2026-11-12", "address": "Salt Lake, Kolkata"},
    "61555": {"item": "AX-220 wireless headphones", "price": "₹4,999", "paid_with": "card",
              "status": "delivered", "delivered": "2026-11-18", "address": "Gachibowli, Hyderabad"},
    "61610": {"item": "Steel water bottle, 750 ml", "price": "₹799", "paid_with": "UPI",
              "status": "delivered", "delivered": "2026-11-17", "address": "Andheri West, Mumbai"},
}

# How long each kind of item is covered after delivery (help_center/warranty.md), in days.
WARRANTY_DAYS = {"AX-220": 730, "AX-200": 365, "Trail Runner": 90, "Steel water bottle": 7}

PAGES = {p.stem: p.read_text().split("\n", 1)[1].strip() for p in sorted((Path(__file__).parent / "help_center").glob("*.md"))}


class Shop:
    """One fresh copy of the orders per message."""

    def __init__(self):
        self.orders = copy.deepcopy(ORDERS)

    def get_order(self, order_id: str) -> dict:
        order = self.orders.get(str(order_id).strip().lstrip("#"))
        return {"order_id": order_id, **order} if order else {"error": f"no order {order_id}"}

    def check_order(self, order_id: str, question: str) -> dict:
        """A yes/no question about one order that code answers, so a window never rests on the model's date maths.
        question: refund_window_open, exchange_window_open, warranty_open."""
        order = self.orders.get(str(order_id).strip().lstrip("#"))
        if not order:
            return {"error": f"no order {order_id}"}
        if question == "warranty_open":
            days = next(d for name, d in WARRANTY_DAYS.items() if order["item"].startswith(name))
        elif question in ("refund_window_open", "exchange_window_open"):
            days = 30 if question == "refund_window_open" else 15
        else:
            return {"error": f"unknown question {question}; ask refund_window_open, exchange_window_open or warranty_open"}
        delivered = datetime.date.fromisoformat(order["delivered"])
        last_day = delivered + datetime.timedelta(days=days)
        return {"answer": "yes" if TODAY <= last_day else "no", "delivered": order["delivered"],
                "days_since_delivery": (TODAY - delivered).days, "last_day": str(last_day)}

    def call(self, name: str, args: dict) -> dict:
        """Run a tool. Arguments the tool doesn't take go back to the model as an error it can fix (lesson 16)."""
        method = getattr(self, name)
        allowed = set(inspect.signature(method).parameters)
        unknown = sorted(set(args) - allowed)
        if unknown:
            return {"error": f"{name} doesn't take {', '.join(unknown)}; it takes only {', '.join(sorted(allowed))}"}
        return method(**args)


GET_ORDER = {"type": "function", "function": {
    "name": "get_order", "description": "Look up one order: item, price, payment method, status and dates.",
    "parameters": {"type": "object", "properties": {
        "order_id": {"type": "string", "description": "The order number, digits only, e.g. 58213"}},
        "required": ["order_id"]}}}
CHECK_ORDER = {"type": "function", "function": {
    "name": "check_order", "description": "Answer a yes/no question about one order's time windows, worked out by the shop's code.",
    "parameters": {"type": "object", "properties": {
        "order_id": {"type": "string", "description": "The order number"},
        "question": {"type": "string", "enum": ["refund_window_open", "exchange_window_open", "warranty_open"]}},
        "required": ["order_id", "question"]}}}
TOOLS = [GET_ORDER, CHECK_ORDER]
