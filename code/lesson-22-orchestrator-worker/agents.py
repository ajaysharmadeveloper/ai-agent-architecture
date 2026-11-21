"""Ways to answer one customer message that asks for several things.

single:            one agent with every tool and the three pages the tickets need.
single_all_pages:  the same agent carrying the whole help centre (ten pages), the way a real one grows.
orchestrator_v1:   a coordinator plans, hands each part to a narrow worker, and writes the reply from what the
                   workers SAY they did. This is the version I built first.
orchestrator:      the same, but the plan names the action each task needs, and code checks every worker's tool log
                   for it. A missing call gets one retry. The coordinator writes the reply from the checked results,
                   not from the worker's own summary.
"""
import json
from concurrent.futures import ThreadPoolExecutor

import local_llm
from shop import CHANGE_ADDRESS, GET_ORDER, PAGES, START_REFUND, TODAY, Shop

MAX_TURNS = 8
TICKET_PAGES = ["warranty", "returns-and-refunds", "shipping-and-delivery"]


def run_tool_loop(system: str, user: str, tools: list[dict], shop: Shop) -> tuple[str, list[dict]]:
    """The agent loop from lesson 1: call the model, run any tools it asks for, repeat until it answers.
    Returns the answer and the log of every tool call that really ran."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    log = []
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=tools)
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


def pages_text(names: list[str]) -> str:
    return "\n\n".join(f"# {name}\n{PAGES[name]}" for name in names)


# ---------- one agent with everything ----------

def single_system(page_names: list[str]) -> str:
    return f"""You are the support agent for an online shop. Today is {TODAY}.
Use the tools to look up and change orders. Answer every question in the customer's message, using only the
tools' results and the help-centre pages below. Write one short reply to the customer.

{pages_text(page_names)}"""


def single_agent(ticket: str, shop: Shop, all_pages: bool = False) -> dict:
    reply, _ = run_tool_loop(single_system(list(PAGES) if all_pages else TICKET_PAGES), ticket,
                             [GET_ORDER, CHANGE_ADDRESS, START_REFUND], shop)
    return {"reply": reply, "tasks": []}


# ---------- the workers: each one narrow ----------

WORKERS = {
    "orders": {"job": "order status, delivery dates, shipping fees and delivery address changes",
               "tools": [GET_ORDER, CHANGE_ADDRESS], "pages": ["shipping-and-delivery"]},
    "refunds": {"job": "refunds: whether an order can be refunded, starting the refund, and how the money comes back",
                "tools": [GET_ORDER, START_REFUND], "pages": ["returns-and-refunds"]},
    "warranty": {"job": "warranty: how long a product is covered, what is and isn't covered, and how to claim",
                 "tools": [GET_ORDER], "pages": ["warranty"]},
}

V1_RULES = "Do the task you are given with your tools and the pages below."
EVIDENCE_RULES = """Do the task you are given with your tools and the pages below. Look up every order you are asked
about with get_order before you say anything about it. If the task asks you to refund an order or change an address,
call that tool, and report only what the tool returned. Never say you did something unless a tool did it."""


def worker_system(name: str, evidence: bool = True) -> str:
    w = WORKERS[name]
    return f"""You are the {name} specialist for an online shop. Today is {TODAY}. You handle only: {w['job']}.
{EVIDENCE_RULES if evidence else V1_RULES} Report back to your coordinator in two or three plain sentences: what
you found, what you did, and anything the customer must do next. Never invent a fact.

{pages_text(w['pages'])}"""


def run_worker(name: str, task: str, shop: Shop, evidence: bool) -> dict:
    said, log = run_tool_loop(worker_system(name, evidence), task, WORKERS[name]["tools"], shop)
    return {"said": said, "log": log}


def report_for(task: dict, result: dict, evidence: bool) -> str:
    text = f"[{task['worker']}] task: {task['task']}\nworker says: {result['said']}"
    if not evidence:
        return text
    calls = "\n".join(f"  {c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) -> "
                      f"{json.dumps(c['result'], ensure_ascii=False)}" for c in result["log"]) or "  (none)"
    checked = "\n".join(f"  {line}" for line in result.get("checked", [])) or "  (no action asked)"
    return f"{text}\ntool calls that really ran:\n{calls}\nchecked by code:\n{checked}"


# ---------- the orchestrator: plan, delegate, write one reply ----------

PLAN_SCHEMA = {
    "type": "object",
    "properties": {"tasks": {"type": "array", "items": {
        "type": "object",
        "properties": {"worker": {"type": "string", "enum": list(WORKERS)}, "task": {"type": "string"}},
        "required": ["worker", "task"]}}},
    "required": ["tasks"],
}

ACTION_TOOL = {"refund": "start_refund", "change_address": "change_address"}
CHECKED_SCHEMA = {
    "type": "object",
    "properties": {"tasks": {"type": "array", "items": {
        "type": "object",
        "properties": {"worker": {"type": "string", "enum": list(WORKERS)}, "task": {"type": "string"},
                       "action": {"type": "string", "enum": ["none", *ACTION_TOOL]},
                       "order_ids": {"type": "array", "items": {"type": "string"}}},
        "required": ["worker", "task", "action", "order_ids"]}}},
    "required": ["tasks"],
}

WORKER_LIST = "\n".join(f"- {name}: {w['job']}" for name, w in WORKERS.items())

PLAN_SYSTEM = f"""You coordinate a support team. Split the customer's message into parts and give each part to one
worker. Workers:
{WORKER_LIST}
The worker never sees the customer's message, only your task. So every task must stand on its own:
1. the objective, in one sentence
2. every fact the worker needs, copied from the message: order numbers, addresses, amounts, the exact request
3. what to report back
4. what not to do (stay on this one part)
Use one task per part. Don't create a task nobody asked for.
Reply with JSON: {{"tasks": [{{"worker": "...", "task": "..."}}]}}"""

CHECKED_PLAN = PLAN_SYSTEM.replace(
    'Reply with JSON: {{"tasks": [{{"worker": "...", "task": "..."}}]}}'.replace("{{", "{").replace("}}", "}"),
    'For each task also say which action the customer asked for ("refund", "change_address" or "none") and the '
    'order numbers it is about.\nReply with JSON: {"tasks": [{"worker": "...", "task": "...", "action": "...", '
    '"order_ids": ["..."]}]}')

V1_SYNTH = f"""You are the support agent for an online shop. Today is {TODAY}. Your specialists have handled the
parts of the customer's message. Write one short reply to the customer that answers every question they asked,
using only what the specialists reported. Don't add facts they didn't report."""

EVIDENCE_SYNTH = V1_SYNTH + """
Each report ends with lines checked by code against the tools. Those lines are the truth: if one says refused or
not done, tell the customer that, whatever the worker says."""


def plan(ticket: str, checked: bool = False) -> list[dict]:
    message = local_llm.chat_messages(
        [{"role": "system", "content": CHECKED_PLAN if checked else PLAN_SYSTEM}, {"role": "user", "content": ticket}],
        json_schema=CHECKED_SCHEMA if checked else PLAN_SCHEMA)
    return parse_plan(message["content"])


def missing_calls(task: dict, log: list[dict]) -> list[str]:
    """Order ids whose requested action has no matching tool call in the worker's log."""
    tool_name = ACTION_TOOL.get(task.get("action", "none"))
    if not tool_name:
        return []
    done = {str(c["args"].get("order_id", "")).strip().lstrip("#") for c in log if c["tool"] == tool_name}
    return [o for o in task.get("order_ids", []) if o.strip().lstrip("#") not in done]


def checked_lines(task: dict, log: list[dict]) -> list[str]:
    tool_name = ACTION_TOOL.get(task.get("action", "none"))
    if not tool_name:
        return []
    lines = []
    for order_id in task.get("order_ids", []):
        calls = [c for c in log if c["tool"] == tool_name and str(c["args"].get("order_id", "")).lstrip("#") == order_id.lstrip("#")]
        if not calls:
            lines.append(f"{tool_name} {order_id}: NOT DONE, no tool call")
        else:
            result = calls[-1]["result"]
            verdict = "DONE" if "ok" in result else "REFUSED"
            lines.append(f"{tool_name} {order_id}: {verdict}, {next(iter(result.values()))}")
    return lines


def run_checked_worker(task: dict, shop: Shop) -> dict:
    result = run_worker(task["worker"], task["task"], shop, evidence=True)
    missing = missing_calls(task, result["log"])
    if missing:  # one retry, told exactly what is missing
        tool_name = ACTION_TOOL[task["action"]]
        nudge = (f"{task['task']}\n\nYour tool log shows no {tool_name} call for order {', '.join(missing)}. "
                 f"Call {tool_name} for it now, then report what the tool returned.")
        retry = run_worker(task["worker"], nudge, shop, evidence=True)
        result = {"said": retry["said"], "log": result["log"] + retry["log"], "retried": missing}
    result["checked"] = checked_lines(task, result["log"])
    return result


def parse_plan(text: str) -> list[dict]:
    tasks = json.loads(text)["tasks"]
    return [t for t in tasks if t.get("worker") in WORKERS and t.get("task", "").strip()]


def orchestrator(ticket: str, shop: Shop, evidence: bool = True) -> dict:
    tasks = plan(ticket, checked=evidence)
    work = (lambda t: run_checked_worker(t, shop)) if evidence else (lambda t: run_worker(t["worker"], t["task"], shop, False))
    with ThreadPoolExecutor(max_workers=max(1, len(tasks))) as pool:  # workers run at the same time
        results = list(pool.map(work, tasks))
    report = "\n\n".join(report_for(t, r, evidence) for t, r in zip(tasks, results))
    message = local_llm.chat_messages([
        {"role": "system", "content": EVIDENCE_SYNTH if evidence else V1_SYNTH},
        {"role": "user", "content": f"Customer's message:\n{ticket}\n\nWhat your specialists reported:\n{report}"}])
    return {"reply": message["content"].strip(), "tasks": [{**t, **r} for t, r in zip(tasks, results)]}
