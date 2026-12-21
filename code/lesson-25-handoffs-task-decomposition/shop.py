"""Lesson 25 (copied from lesson 24). The shop: its orders, the three tools an agent can call, and the help-centre pages.

The tools enforce the shop's rules themselves (a refund outside 30 days or an address change on a
shipped order is refused), so a bad model decision can't break anything. What we measure is whether
the reply to the customer is right and complete.
"""
import copy
import inspect
import datetime
from pathlib import Path

TODAY = datetime.date(2026, 11, 21)  # fixed, so every run sees the same windows

ORDERS = {
    "58213": {"item": "AX-220 wireless headphones", "price": "₹4,999", "paid_with": "UPI",
              "status": "delivered", "delivered": "2026-11-03", "address": "Kothrud, Pune"},
    "60117": {"item": "AX-200 wired headphones", "price": "₹1,299", "paid_with": "card",
              "status": "shipped", "shipped": "2026-11-19", "estimated_delivery": "2026-11-25",
              "address": "Aundh, Pune"},
    "60455": {"item": "AX-220 Pro noise cancelling headphones", "price": "₹8,999", "paid_with": "card",
              "status": "delivered", "delivered": "2026-10-02", "address": "Indiranagar, Bengaluru"},
    "61002": {"item": "Trail Runner shoes, size 9", "price": "₹3,499", "paid_with": "cash on delivery",
              "status": "delivered", "delivered": "2026-11-12", "address": "Salt Lake, Kolkata"},
    "61230": {"item": "Steel water bottle, 750 ml", "price": "₹799", "paid_with": "UPI",
              "status": "processing", "address": "Andheri West, Mumbai"},
    "61555": {"item": "AX-220 wireless headphones", "price": "₹4,999", "paid_with": "card",
              "status": "delivered", "delivered": "2026-11-18", "address": "Gachibowli, Hyderabad"},
}

PAGES = {p.stem: p.read_text().split("\n", 1)[1].strip() for p in sorted((Path(__file__).parent / "help_center").glob("*.md"))}


class Shop:
    """One fresh copy of the orders per ticket, plus a log of what the tools actually did."""

    def __init__(self):
        self.orders = copy.deepcopy(ORDERS)
        self.actions: list[str] = []

    def get_order(self, order_id: str) -> dict:
        order = self.orders.get(str(order_id).strip().lstrip("#"))
        return {"order_id": order_id, **order} if order else {"error": f"no order {order_id}"}

    def check_order(self, order_id: str, question: str) -> dict:
        """Lesson 25. A yes/no check that code answers, so a condition that gates an action never rests on the
        model's date maths. question: refund_window_open, exchange_window_open, not_shipped_yet, delivered."""
        order = self.orders.get(str(order_id).strip().lstrip("#"))
        if not order:
            return {"error": f"no order {order_id}"}
        if question == "not_shipped_yet":
            return {"answer": "yes" if order["status"] == "processing" else "no", "status": order["status"]}
        if question == "delivered":
            return {"answer": "yes" if order["status"] == "delivered" else "no", "status": order["status"]}
        windows = {"refund_window_open": 30, "exchange_window_open": 15}
        if question not in windows:
            return {"error": f"unknown question {question}; ask one of not_shipped_yet, delivered, {', '.join(windows)}"}
        if order["status"] != "delivered":
            return {"answer": "no", "status": order["status"]}
        delivered = datetime.date.fromisoformat(order["delivered"])
        last_day = delivered + datetime.timedelta(days=windows[question])
        return {"answer": "yes" if TODAY <= last_day else "no", "delivered": order["delivered"],
                "days_since_delivery": (TODAY - delivered).days, "last_day": str(last_day)}

    def change_address(self, order_id: str, new_address: str) -> dict:
        order = self.orders.get(str(order_id).strip().lstrip("#"))
        if not order:
            return {"error": f"no order {order_id}"}
        if order["status"] != "processing":
            return {"refused": f"order {order_id} is {order['status']}; the address is locked once it leaves the warehouse"}
        order["address"] = new_address
        self.actions.append(f"address {order_id}")
        return {"ok": f"address for {order_id} changed to {new_address}"}

    def start_refund(self, order_id: str) -> dict:
        order = self.orders.get(str(order_id).strip().lstrip("#"))
        if not order:
            return {"error": f"no order {order_id}"}
        if order["status"] != "delivered":
            return {"refused": f"order {order_id} is {order['status']}; it can be refunded only after delivery"}
        delivered = datetime.date.fromisoformat(order["delivered"])
        last_day = delivered + datetime.timedelta(days=30)
        if TODAY > last_day:
            return {"refused": f"order {order_id} was delivered on {order['delivered']}; the 30 day refund window ended on {last_day}"}
        self.actions.append(f"refund {order_id}")
        return {"ok": f"refund started for {order_id}, {order['price']}, paid with {order['paid_with']}"}

    def call(self, name: str, args: dict) -> dict:
        """Run a tool. A call with arguments the tool doesn't take goes back to the model as an error it can read
        and fix (lesson 16), instead of crashing the loop or silently dropping the argument."""
        method = getattr(self, name)
        allowed = set(inspect.signature(method).parameters)
        unknown = sorted(set(args) - allowed)
        if unknown:
            return {"error": f"{name} doesn't take {', '.join(unknown)}; it takes only {', '.join(sorted(allowed))}"}
        return method(**args)


def tool(name: str, description: str, **params: str) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
                       "required": list(params)}}}


GET_ORDER = tool("get_order", "Look up one order: item, price, payment method, status and dates.",
                 order_id="The order number, digits only, e.g. 58213")
CHANGE_ADDRESS = tool("change_address", "Change the delivery address of an order that has not shipped yet.",
                      order_id="The order number", new_address="The full new address")
CHECK_ORDER = {"type": "function", "function": {
    "name": "check_order", "description": "Answer a yes/no question about one order, worked out by the shop's code.",
    "parameters": {"type": "object", "properties": {
        "order_id": {"type": "string", "description": "The order number"},
        "question": {"type": "string", "enum": ["refund_window_open", "exchange_window_open", "not_shipped_yet", "delivered"]}},
        "required": ["order_id", "question"]}}}
START_REFUND = tool("start_refund", "Start a full refund for a delivered order, within 30 days of delivery.",
                    order_id="The order number")
