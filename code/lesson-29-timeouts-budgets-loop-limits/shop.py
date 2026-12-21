"""Lesson 29. The shop for "where is my order" questions: an order lookup and a courier tracking tool.

Two things in here are the kind of trouble that makes a real agent hang or run forever:
- 62300 went with a courier whose tracking API is slow: every call takes SLOW_SECONDS before it answers.
- 61230 hasn't shipped and 61999 doesn't exist, so neither has a delivery date. That only matters because of a bug in
  limits.py's answer check, which (like a lot of first versions) expects every order to exist and to have one.
"""
import copy
import datetime
import time

TODAY = datetime.date(2026, 11, 21)
SLOW_SECONDS = 30

ORDERS = {
    "58213": {"item": "AX-220 wireless headphones", "status": "delivered", "delivered": "2026-11-03", "courier": "BlueDart"},
    "60117": {"item": "AX-200 wired headphones", "status": "shipped", "shipped": "2026-11-19",
              "estimated_delivery": "2026-11-25", "courier": "BlueDart"},
    "61230": {"item": "Steel water bottle, 750 ml", "status": "processing", "courier": "not assigned yet"},
    "61555": {"item": "AX-220 wireless headphones", "status": "delivered", "delivered": "2026-11-18", "courier": "BlueDart"},
    "62300": {"item": "Trail Runner shoes, size 10", "status": "shipped", "shipped": "2026-11-20",
              "estimated_delivery": "2026-11-24", "courier": "SlowPost"},
}

TRACKING = {
    "58213": {"status": "delivered", "delivered": "2026-11-03", "last_scan": "Kothrud, Pune"},
    "60117": {"status": "in transit", "last_scan": "Pune hub, 2026-11-20", "estimated_delivery": "2026-11-25"},
    "61555": {"status": "delivered", "delivered": "2026-11-18", "last_scan": "Gachibowli, Hyderabad"},
    "62300": {"status": "in transit", "last_scan": "Nagpur hub, 2026-11-21", "estimated_delivery": "2026-11-24"},
}


class Shop:
    """One fresh copy per message, plus a log of every tool call, so we can count the repeats."""

    def __init__(self):
        self.orders = copy.deepcopy(ORDERS)
        self.calls: list[tuple[str, str]] = []

    def get_order(self, order_id: str) -> dict:
        key = str(order_id).strip().lstrip("#")
        self.calls.append(("get_order", key))
        return {"order_id": key, **self.orders[key]} if key in self.orders else {"error": f"no order {order_id}"}

    def track_shipment(self, order_id: str) -> dict:
        key = str(order_id).strip().lstrip("#")
        self.calls.append(("track_shipment", key))
        if key not in self.orders:
            return {"error": f"no shipment for order {order_id}"}
        if self.orders[key]["status"] == "processing":
            return {"status": "not shipped", "message": "No courier scan yet."}
        if self.orders[key]["courier"] == "SlowPost":
            time.sleep(SLOW_SECONDS)  # the courier's API, not ours
        return {"order_id": key, **TRACKING[key]}

    def call(self, name: str, args: dict) -> dict:
        return getattr(self, name)(**args)


def tool(name: str, description: str) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {"order_id": {"type": "string", "description": "The order number, digits only"}},
        "required": ["order_id"]}}}


TOOLS = [tool("get_order", "Look up one order: its item, status, dates, estimated delivery and courier."),
         tool("track_shipment", "Get the courier's live tracking for one order: status and last scan.")]
