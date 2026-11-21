"""Three ways to wire the same six specialists.

flat:          one supervisor plans for all six, hands out the parts, writes the reply (lesson 22's pattern, with
               code checking every requested refund or address change against the tool log).
hierarchical:  a top supervisor hands parts to two team leads; each lead plans for its own three specialists.
peer_to_peer:  no supervisor. A front desk agent hands the whole conversation to a specialist, who can hand it
               to any other specialist, and whoever is holding it when it stops writes the reply.
"""
import json
from concurrent.futures import ThreadPoolExecutor

import local_llm
from shop import CHANGE_ADDRESS, GET_ORDER, PAGES, START_REFUND, TODAY, Shop, tool

MAX_TURNS = 8
MAX_HANDOFFS = 6

SPECIALISTS = {
    "orders": {"job": "order status, delivery dates, shipping fees and delivery address changes",
               "tools": [GET_ORDER, CHANGE_ADDRESS], "pages": ["shipping-and-delivery"]},
    "refunds": {"job": "whether an order can be refunded, starting the refund, and how the money comes back",
                "tools": [GET_ORDER, START_REFUND], "pages": ["returns-and-refunds"]},
    "payments": {"job": "ways to pay, failed payments, deducted money, EMI",
                 "tools": [], "pages": ["payments"]},
    "warranty": {"job": "how long a product is covered, what is and isn't covered, and how to claim",
                 "tools": [GET_ORDER], "pages": ["warranty"]},
    "exchanges": {"job": "size exchanges and what can't be exchanged",
                  "tools": [GET_ORDER], "pages": ["exchanges"]},
    "product_care": {"job": "charging, battery life, cleaning and looking after products",
                     "tools": [], "pages": ["product-care"]},
}

TEAMS = {
    "orders_team": {"job": "anything about an order, a refund or a payment", "members": ["orders", "refunds", "payments"]},
    "product_team": {"job": "anything about a product: warranty, exchanges, charging and care",
                     "members": ["warranty", "exchanges", "product_care"]},
}


def run_tool_loop(system: str, user: str, tools: list[dict], shop: Shop) -> tuple[str, list[dict]]:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    log = []
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=tools or None)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return message.get("content", "").strip(), log
        for call in calls:
            name, args = call["function"]["name"], call["function"]["arguments"]
            result = shop.call(name, args)
            log.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)})
    return "(stopped: too many turns)", log


def specialist_system(name: str) -> str:
    s = SPECIALISTS[name]
    pages = "\n\n".join(f"# {p}\n{PAGES[p]}" for p in s["pages"])
    return f"""You are the {name} specialist for an online shop. Today is {TODAY}. You handle only: {s['job']}.
Do the task you are given with your tools and the page below. Look up every order you are asked about with
get_order before you say anything about it. If the task asks you to refund an order or change an address, call that
tool, and report only what the tool returned. Never say you did something unless a tool did it. Report back in two or three plain sentences: what you
found, what you did, and anything the customer must do next. Never invent a fact.

{pages}"""


ACTION_TOOL = {"refund": "start_refund", "change_address": "change_address"}


def missing_calls(task: dict, log: list[dict]) -> list[str]:
    tool_name = ACTION_TOOL.get(task.get("action", "none"))
    if not tool_name:
        return []
    done = {str(c["args"].get("order_id", "")).strip().lstrip("#") for c in log if c["tool"] == tool_name}
    return [o for o in task.get("order_ids", []) if o.strip().lstrip("#") not in done]


def checked_lines(task: dict, log: list[dict]) -> list[str]:
    tool_name = ACTION_TOOL.get(task.get("action", "none"))
    lines = []
    for order_id in task.get("order_ids", []) if tool_name else []:
        calls = [c for c in log if c["tool"] == tool_name and str(c["args"].get("order_id", "")).lstrip("#") == order_id.lstrip("#")]
        if not calls:
            lines.append(f"{tool_name} {order_id}: NOT DONE, no tool call")
        else:
            result = calls[-1]["result"]
            lines.append(f"{tool_name} {order_id}: {'DONE' if 'ok' in result else 'REFUSED'}, {next(iter(result.values()))}")
    return lines


def run_specialist(task: dict, shop: Shop) -> dict:
    """Run one specialist, check its tool log in code, retry once if a requested action is missing."""
    name = task["member"]
    said, log = run_tool_loop(specialist_system(name), task["task"], SPECIALISTS[name]["tools"], shop)
    missing = missing_calls(task, log)
    if missing:
        tool_name = ACTION_TOOL[task["action"]]
        nudge = (f"{task['task']}\n\nYour tool log shows no {tool_name} call for order {', '.join(missing)}. "
                 f"Call {tool_name} for it now, then report what the tool returned.")
        said, more = run_tool_loop(specialist_system(name), nudge, SPECIALISTS[name]["tools"], shop)
        log += more
    return {"said": said, "checked": checked_lines(task, log)}


# ---------- a supervisor: plan, delegate, combine (used by flat and by each level of the hierarchy) ----------

def plan_prompt(team: dict[str, str]) -> str:
    listing = "\n".join(f"- {name}: {job}" for name, job in team.items())
    return f"""You coordinate a support team. Split the request into parts and give each part to one member.
Members:
{listing}
The member never sees the original request, only your task. So every task must stand on its own:
1. the objective, in one sentence
2. every fact the member needs, copied from the request: order numbers, addresses, amounts, the exact ask
3. what to report back
4. what not to do (stay on this one part)
Use one task per part. Don't create a task nobody asked for.
For each task also say which action the customer asked for ("refund", "change_address" or "none") and the order
numbers it is about.
Reply with JSON: {{"tasks": [{{"member": "...", "task": "...", "action": "...", "order_ids": ["..."]}}]}}"""


def plan(request: str, team: dict[str, str]) -> list[dict]:
    schema = {"type": "object", "required": ["tasks"], "properties": {"tasks": {"type": "array", "items": {
        "type": "object", "required": ["member", "task", "action", "order_ids"],
        "properties": {"member": {"type": "string", "enum": list(team)}, "task": {"type": "string"},
                       "action": {"type": "string", "enum": ["none", *ACTION_TOOL]},
                       "order_ids": {"type": "array", "items": {"type": "string"}}}}}}}
    message = local_llm.chat_messages([{"role": "system", "content": plan_prompt(team)},
                                       {"role": "user", "content": request}], json_schema=schema)
    return [t for t in json.loads(message["content"])["tasks"] if t.get("member") in team and t.get("task", "").strip()]


def supervise(request: str, team: dict[str, str], run_member, write_for: str, trace: list) -> dict:
    """Plan, run every member at the same time, then write one reply (or one report for the level above).
    Returns {"said": text, "checked": every line code checked against the tools, from this level and below}."""
    tasks = plan(request, team)
    with ThreadPoolExecutor(max_workers=max(1, len(tasks))) as pool:
        results = list(pool.map(run_member, tasks))
    trace += [f"{t['member']} <- {t['task']}" for t in tasks]
    checked = [line for r in results for line in r["checked"]]
    report = "\n\n".join(f"[{t['member']}] task: {t['task']}\nresult: {r['said']}" for t, r in zip(tasks, results))
    report += "\n\nChecked by code against the tools (these lines are the truth):\n" + ("\n".join(checked) or "(no action asked)")
    goal = ("Write one short reply to the customer that answers every question they asked"
            if write_for == "customer" else "Write a short report for your supervisor covering every part")
    message = local_llm.chat_messages([
        {"role": "system", "content": f"You are a support coordinator. Today is {TODAY}. {goal}, using only what your "
                                      "team reported. Don't add facts they didn't report. If a checked line says "
                                      "refused or not done, say that, whatever a member says."},
        {"role": "user", "content": f"Request:\n{request}\n\nWhat your team reported:\n{report}"}])
    return {"said": message["content"].strip(), "checked": checked}


def flat(ticket: str, shop: Shop) -> dict:
    trace: list[str] = []
    team = {name: s["job"] for name, s in SPECIALISTS.items()}
    out = supervise(ticket, team, lambda task: run_specialist(task, shop), "customer", trace)
    return {"reply": out["said"], "trace": trace}


def hierarchical(ticket: str, shop: Shop) -> dict:
    trace: list[str] = []

    def run_lead(task: dict) -> dict:
        team = {m: SPECIALISTS[m]["job"] for m in TEAMS[task["member"]]["members"]}
        return supervise(task["task"], team, lambda t: run_specialist(t, shop), "supervisor", trace)

    top_team = {lead: t["job"] for lead, t in TEAMS.items()}
    out = supervise(ticket, top_team, run_lead, "customer", trace)
    return {"reply": out["said"], "trace": trace}


# ---------- peer to peer: agents hand the conversation to each other ----------

def transfer_tool(name: str) -> dict:
    return tool(f"transfer_to_{name}", f"Hand this conversation to the {name} specialist ({SPECIALISTS[name]['job']}).",
                reason="One line on why")


def peer_system(name: str) -> str:
    if name == "front_desk":
        return f"""You are the front desk of an online shop's support team. Today is {TODAY}. You can't look anything up
yourself. Hand the conversation to the specialist who should handle it, with a transfer tool."""
    return specialist_system(name).replace("Report back in two or three plain sentences: what you\nfound, what you did, "
                                           "and anything the customer must do next.",
                                           "If part of the customer's message belongs to another specialist, hand the "
                                           "conversation to them with a transfer tool. When every part is handled, write "
                                           "the reply to the customer.")


def peer_to_peer(ticket: str, shop: Shop) -> dict:
    current, trace = "front_desk", []
    messages = [{"role": "user", "content": ticket}]
    for _ in range(MAX_TURNS * 2):
        own = [] if current == "front_desk" else SPECIALISTS[current]["tools"]
        tools = own + [transfer_tool(n) for n in SPECIALISTS if n != current]
        message = local_llm.chat_messages([{"role": "system", "content": peer_system(current)}] + messages, tools=tools)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            trace.append(f"{current} replied")
            return {"reply": message.get("content", "").strip(), "trace": trace}
        for call in calls:
            name, args = call["function"]["name"], call["function"]["arguments"]
            if name.startswith("transfer_to_"):
                target = name.removeprefix("transfer_to_")
                trace.append(f"{current} -> {target}")
                content = f"Transferred to {target}."
                if sum("->" in step for step in trace) > MAX_HANDOFFS:
                    trace.append("stopped: too many handoffs")
                    return {"reply": "(stopped: too many handoffs)", "trace": trace}
                current = target
            else:
                content = json.dumps(shop.call(name, args), ensure_ascii=False)
            messages.append({"role": "tool", "tool_name": name, "content": content})
    trace.append("stopped: too many turns")
    return {"reply": "(stopped: too many turns)", "trace": trace}


def handoffs(trace: list[str]) -> int:
    return sum("->" in step for step in trace)


def ping_pongs(trace: list[str]) -> int:
    """How many times the conversation went straight back to the agent that just handed it over (A -> B -> A)."""
    hops = [step.split(" -> ") for step in trace if " -> " in step]
    return sum(1 for a, b in zip(hops, hops[1:]) if a[0] == b[1] and a[1] == b[0])
