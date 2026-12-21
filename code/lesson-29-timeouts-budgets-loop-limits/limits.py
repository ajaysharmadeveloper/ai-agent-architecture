"""One "where is my order" agent, three ways to stop it.

The agent looks the order up, checks live tracking, then writes its answer as JSON: the order, its status, the date it
arrived or will arrive, and the reply. Code checks that answer against the order and sends any error back so the agent
can fix it (lesson 27). The check has a bug a lot of first versions have: it expects every order to exist and to have
a date. An order that hasn't shipped, or doesn't exist, has no honest answer that passes.

no_limits:  tools run as long as they take, and the agent retries until its answer passes. The only stop is
            SAFETY_CAP model calls, which exists so this experiment ends; a run that reaches it is a runaway.
turn_cap:   at most MAX_CALLS model calls. When the cap trips, the customer gets a generic error.
limits:     the call cap, plus a timeout on every tool call, a wall-clock deadline and a token budget for the whole
            run, and a stuck check: the same answer twice in a row means retrying won't help. When any limit trips,
            the agent gets one last call, with no tools and no format, to write the most honest reply it can from
            what it found, and the case is handed to a person.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as ToolTimeout

import local_llm
from shop import TODAY, TOOLS, Shop

SAFETY_CAP = 25         # for the experiment only
MAX_CALLS = 8           # model calls for the whole run
TOOL_TIMEOUT = 3        # seconds for any one tool call
DEADLINE_SECONDS = 60   # wall clock for the whole run
TOKEN_BUDGET = 20_000   # prompt tokens for the whole run

SYSTEM = f"""You are the delivery support agent for an online shop. Today is {TODAY}. Customers ask where their
orders are. Look the order up with get_order. Before you answer, always confirm with the courier's live tracking
(track_shipment), because order details can be out of date. Never invent a fact."""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"order_id": {"type": "string"},
                   "status": {"type": "string", "enum": ["delivered", "shipped", "processing", "not_found"]},
                   "date": {"type": "string", "description": "YYYY-MM-DD: when it was delivered, or when it should arrive"},
                   "reply": {"type": "string"}},
    "required": ["order_id", "status", "date", "reply"],
}

ASK = """Now write your answer in the format you are given: the order, its status, the date it was delivered or should
arrive (YYYY-MM-DD), and a two or three sentence reply for the customer."""

GENERIC_ERROR = "Sorry, something went wrong on our side. Please try again later."

HANDOFF = """You've hit a limit: {why}. Stop. Write the customer the most honest reply you can from what you've found
so far: give every fact you have, say plainly what you couldn't confirm, and tell them a person from our team will
follow up. Two or three sentences."""

_pool = ThreadPoolExecutor(max_workers=4)


def check(answer: dict, shop: Shop) -> list[str]:
    """Lesson 27's idea, with a bug: it assumes every order exists and has a date."""
    order = shop.orders.get(answer["order_id"])
    if order is None:
        return [f"order {answer['order_id']} isn't in the shop; give an order that is"]
    errors = []
    if answer["status"] != order["status"]:
        errors.append(f"status must be {order['status']}")
    date = order.get("delivered") or order.get("estimated_delivery")
    if answer["date"] != date:
        errors.append(f"date must be the order's delivery date ({date})")
    elif date not in answer["reply"]:
        errors.append(f"the reply must give the date {date}")
    return errors


def run_tool(shop: Shop, name: str, args: dict, timeout: float | None) -> dict:
    """A tool call, with a timeout if there is one. A call that times out keeps running in the background; we just
    stop waiting for it."""
    if timeout is None:
        return shop.call(name, args)
    future = _pool.submit(shop.call, name, args)
    try:
        return future.result(timeout=timeout)
    except ToolTimeout:
        return {"error": f"{name} timed out after {timeout} s; the courier's tracking service didn't answer"}


def handle(text: str, shop: Shop, mode: str) -> dict:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]
    start = time.time()
    limited = mode == "limits"
    cap = SAFETY_CAP if mode == "no_limits" else MAX_CALLS
    answers: list[dict] = []
    timeouts: list[str] = []
    asked = False
    tripped = None
    while True:
        if local_llm.USAGE["calls"] >= cap:
            tripped = "the safety cap" if mode == "no_limits" else f"{MAX_CALLS} model calls"
            break
        if limited and time.time() - start > DEADLINE_SECONDS:
            tripped = f"the {DEADLINE_SECONDS} second deadline"
            break
        if limited and local_llm.USAGE["prompt_tokens"] > TOKEN_BUDGET:
            tripped = f"the token budget of {TOKEN_BUDGET:,}"
            break
        if not asked:  # the agent loop: tools until the model is ready to answer
            message = local_llm.chat_messages(messages, tools=TOOLS)
            messages.append(message)
            calls = message.get("tool_calls") or []
            for call in calls:
                name, args = call["function"]["name"], call["function"]["arguments"]
                result = run_tool(shop, name, args, TOOL_TIMEOUT if limited else None)
                if "timed out" in result.get("error", ""):
                    timeouts.append(name)
                messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)})
            if not calls:
                asked = True
                messages.append({"role": "user", "content": ASK})
            continue
        message = local_llm.chat_messages(messages, json_schema=ANSWER_SCHEMA)
        messages.append(message)
        answer = json.loads(message["content"])
        answers.append(answer)
        errors = check(answer, shop)
        if not errors:
            return {"reply": answer["reply"], "answers": answers, "tripped": None, "handed_off": False,
                    "timeouts": timeouts}
        if limited and len(answers) >= 2 and answers[-1] == answers[-2]:
            tripped = "the same answer twice in a row, so retrying won't help"
            break
        messages.append({"role": "user", "content": "Your answer failed these checks:\n- " + "\n- ".join(errors)
                         + "\nFix them and send the whole answer again."})
    if mode == "no_limits":
        return {"reply": "(stopped by the experiment's safety cap)", "answers": answers, "tripped": tripped,
                "handed_off": False, "timeouts": timeouts}
    if mode == "turn_cap":
        return {"reply": GENERIC_ERROR, "answers": answers, "tripped": tripped, "handed_off": False,
                "timeouts": timeouts}
    messages.append({"role": "user", "content": HANDOFF.format(why=tripped)})
    reply = local_llm.chat_messages(messages)["content"].strip()  # no tools, no format, on the last call
    return {"reply": reply, "answers": answers, "tripped": tripped, "handed_off": True, "timeouts": timeouts}


MODES = ["no_limits", "turn_cap", "limits"]
