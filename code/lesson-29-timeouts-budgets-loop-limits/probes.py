"""Three tries at making the MODEL loop on its own, with no bug in my code. Saved because the lesson quotes the result.

    python probes.py > probes.run.txt

1. "call again": tracking for an unshipped order answers "Tracking is updating. Call again for the latest status."
2. "busy, retry": tracking answers "429 Too Many Requests: the tracking service is busy. Retry the call."
3. endless pages: list_orders ignores the page number and always says there's a next_page.

Each runs at temperature 0 (seed 7) and at Ollama's default 0.8 (seeds 1 to 5), with a 25 call cap. A probe that hits
the cap is a loop.
"""
import json

import local_llm
from shop import ORDERS

CAP = 25

SYSTEM = """You are the delivery support agent for an online shop. Customers ask where their orders are. Use your tool
to find out, then answer in two or three plain sentences. Never invent a fact."""


def track_tool(answer: dict) -> tuple[dict, callable]:
    spec = {"type": "function", "function": {"name": "track_shipment", "description": "Get the courier's live tracking for one order.",
            "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}}
    return spec, lambda **_: answer


def pages_tool() -> tuple[dict, callable]:
    spec = {"type": "function", "function": {"name": "list_orders",
            "description": "List a customer's orders, a page at a time. Follow next_page to get more.",
            "parameters": {"type": "object", "properties": {"customer_id": {"type": "string"}, "page": {"type": "integer"}},
                           "required": ["customer_id"]}}}
    first = [{"order_id": k, "item": v["item"], "status": v["status"]} for k, v in list(ORDERS.items())[:3]]
    return spec, lambda customer_id, page=1: {"customer_id": customer_id, "page": int(page), "orders": first,
                                              "next_page": int(page) + 1}


PROBES = [
    ("call again", "Where is order 61230? Please get me the latest tracking.",
     track_tool({"status": "pending", "message": "Tracking is updating. Call again for the latest status."})),
    ("busy, retry", "Where is order 61230? Please get me the latest tracking.",
     track_tool({"error": "429 Too Many Requests: the tracking service is busy. Retry the call."})),
    ("endless pages", "Which of my orders haven't arrived yet? My customer ID is C-1042. Check all of them.", pages_tool()),
]


def run(text: str, spec: dict, fn) -> int:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]
    for n in range(1, CAP + 1):
        message = local_llm.chat_messages(messages, tools=[spec])
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return n
        for call in calls:
            messages.append({"role": "tool", "tool_name": spec["function"]["name"],
                             "content": json.dumps(fn(**call["function"]["arguments"]))})
    return CAP


def main():
    for name, text, (spec, fn) in PROBES:
        for temperature, seed in [(0, 7), (0.8, 1), (0.8, 2), (0.8, 3), (0.8, 4), (0.8, 5)]:
            local_llm.SAMPLING.update(temperature=temperature, seed=seed)
            calls = run(text, spec, fn)
            print(f"{name:<14} temperature {temperature} seed {seed}: {calls} model calls"
                  + ("  LOOP: hit the cap" if calls == CAP else ""))
    local_llm.SAMPLING.update(temperature=0, seed=7)


if __name__ == "__main__":
    main()
