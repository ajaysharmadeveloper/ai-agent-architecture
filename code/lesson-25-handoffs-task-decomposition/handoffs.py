"""Three ways to split one customer message into pieces and hand each piece to a narrow worker.

one_liners:     the coordinator writes one line per piece. Every piece runs at the same time, and each worker
                reports back in its own words. This is how most people build it the first time.
packets:        every piece travels as a handoff packet: the task, the customer's own words for it (code checks
                they really are in the message), the order numbers, and which piece it waits for. A piece that
                waits gets the earlier worker's report and decides for itself whether its condition is met.
                Reports are still free text.
packets_typed:  the same packets, but every worker reports in a fixed format: an outcome, the facts, and what to
                tell the customer. Code reads the outcome and decides whether a waiting piece runs at all.
packets_checked: packets_typed plus the two fixes the first run's trace pointed at. Code checks the plan's
                conditions against the outcomes each piece can actually return (and hands a broken plan back to the
                coordinator once), and a check that decides an action is answered by a tool, check_order, so it
                never rests on the model's date maths.

In all three, the tool calls that really ran travel with every report (lesson 22's check), so the only things that
change are how the job is split, what travels with each piece, and the shape of what comes back.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor

import local_llm
from shop import CHANGE_ADDRESS, CHECK_ORDER, GET_ORDER, PAGES, START_REFUND, TODAY, Shop

MAX_TURNS = 8
ACTIONS = {"start_refund", "change_address"}

WORKERS = {
    "orders": {"job": "order status, delivery dates, cancellations and delivery address changes",
               "tools": [GET_ORDER, CHANGE_ADDRESS], "pages": ["shipping-and-delivery", "cancellations"]},
    "refunds": {"job": "refunds: whether an order can be refunded, starting the refund, and how the money comes back",
                "tools": [GET_ORDER, START_REFUND], "pages": ["returns-and-refunds"]},
    "warranty": {"job": "warranty: what is covered, for how long, and how to claim",
                 "tools": [GET_ORDER], "pages": ["warranty"]},
    "exchanges": {"job": "size exchanges: whether an item can still be exchanged, and how",
                  "tools": [GET_ORDER], "pages": ["exchanges"]},
}
WORKER_LIST = "\n".join(f"- {name}: {w['job']}" for name, w in WORKERS.items())


def pages_text(names: list[str]) -> str:
    return "\n\n".join(f"# {name}\n{PAGES[name]}" for name in names)


def worker_system(name: str) -> str:
    w = WORKERS[name]
    return f"""You are the {name} specialist for an online shop. Today is {TODAY}. You handle only: {w['job']}.
Do the task you are given with your tools and the pages below. Look up every order you are asked about with
get_order before you say anything about it. Never say you did something unless a tool did it. Report back to your
coordinator in two or three plain sentences: what you found, what you did, and anything the customer must do next.
Never invent a fact.

{pages_text(w['pages'])}"""


def run_tool_loop(system: str, user: str, tools: list[dict], shop: Shop) -> tuple[list[dict], list[dict]]:
    """The agent loop from lesson 1. Returns the conversation and the log of every tool call that really ran."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    log = []
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=tools)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return messages, log
        for call in calls:
            name, args = call["function"]["name"], call["function"]["arguments"]
            result = shop.call(name, args)
            log.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)})
    messages.append({"role": "assistant", "content": "(stopped: too many turns)"})
    return messages, log


# ---------- splitting the job ----------

ONE_LINE_SCHEMA = {
    "type": "object",
    "properties": {"pieces": {"type": "array", "items": {
        "type": "object",
        "properties": {"worker": {"type": "string", "enum": list(WORKERS)}, "task": {"type": "string"}},
        "required": ["worker", "task"]}}},
    "required": ["pieces"],
}

ONE_LINE_PLAN = f"""You coordinate a support team. Split the customer's message into pieces and give each piece to
one worker, as one short line. Workers:
{WORKER_LIST}
The worker sees only your line. Don't create a piece nobody asked for.
Reply with JSON: {{"pieces": [{{"worker": "...", "task": "..."}}]}}"""

OUTCOMES = ["yes", "no", "done", "refused"]

PACKET_SCHEMA = {
    "type": "object",
    "properties": {"pieces": {"type": "array", "items": {
        "type": "object",
        "properties": {"worker": {"type": "string", "enum": list(WORKERS)},
                       "task": {"type": "string"},
                       "quote": {"type": "string"},
                       "order_ids": {"type": "array", "items": {"type": "string"}},
                       "waits_for": {"type": "integer"},
                       "run_if": {"type": "string", "enum": ["always", *OUTCOMES]}},
        "required": ["worker", "task", "quote", "order_ids", "waits_for", "run_if"]}}},
    "required": ["pieces"],
}

PACKET_PLAN = f"""You coordinate a support team. Split the customer's message into pieces. One piece is one outcome
the customer wants, given to one worker. Workers:
{WORKER_LIST}
The worker never sees the customer's message, only the piece. For every piece write:
- worker
- task: the objective in one sentence
- quote: the customer's exact words this piece is about, copied character for character from the message
- order_ids: the order numbers this piece is about
- waits_for: if this piece depends on what another piece finds out (the customer said "if", "only if",
  "otherwise", "whichever"), the number of that piece, counting from 1. Otherwise 0.
- run_if: run this piece only if the piece it waits for came back with this outcome: "yes" or "no" for a check,
  "done" or "refused" for an action. "always" if it waits for nothing.
When an action depends on a check, make the check its own piece and let the action wait for it.
Don't create a piece nobody asked for.
Reply with JSON: {{"pieces": [{{"worker": "...", "task": "...", "quote": "...", "order_ids": ["..."],
"waits_for": 0, "run_if": "always"}}]}}"""


KINDS = {"check": ["yes", "no"], "action": ["done", "refused"], "answer": ["done"]}  # what each kind can return

CHECKED_SCHEMA = json.loads(json.dumps(PACKET_SCHEMA))
CHECKED_SCHEMA["properties"]["pieces"]["items"]["properties"]["kind"] = {"type": "string", "enum": list(KINDS)}
CHECKED_SCHEMA["properties"]["pieces"]["items"]["required"].append("kind")

CHECKED_PLAN = PACKET_PLAN.replace("- worker\n", """- worker
- kind: "check" for a yes/no question that decides whether another piece runs, "action" for a refund or an address
  change, "answer" for information the customer asked for. A check comes back "yes" or "no", an action "done" or
  "refused", an answer "done".
""", 1).replace('"run_if": "always"}]}', '"run_if": "always", "kind": "..."}]}')


def contract_errors(pieces: list[dict]) -> list[str]:
    """A condition can only match an outcome the piece it waits for is able to return."""
    errors = []
    for p in pieces:
        if p["waits_for"]:
            earlier = pieces[p["waits_for"] - 1]
            if p["run_if"] not in KINDS[earlier["kind"]]:
                errors.append(f"piece {p['number']} runs if piece {earlier['number']} is \"{p['run_if']}\", but piece "
                              f"{earlier['number']} is {earlier['kind']} and can only come back "
                              f"{' or '.join(KINDS[earlier['kind']])}")
    return errors


def read_plan(content: str, ticket: str, one_line: bool) -> list[dict]:
    pieces = [p for p in json.loads(content)["pieces"] if p.get("task", "").strip()]
    for number, piece in enumerate(pieces, start=1):
        piece["number"] = number
        if one_line:
            piece.update(quote="", order_ids=[], waits_for=0, run_if="always")
        else:
            piece["quote_is_real"] = quote_is_real(piece["quote"], ticket)
            if not 0 < piece["waits_for"] < number:  # it can only wait for an earlier piece
                piece["waits_for"], piece["run_if"] = 0, "always"
    return pieces


def plan(ticket: str, mode: str) -> tuple[list[dict], list[str]]:
    """Returns the pieces, and for packets_checked the contract errors code sent back (empty if the plan was fine)."""
    one_line, checked = mode == "one_liners", mode == "packets_checked"
    system = ONE_LINE_PLAN if one_line else CHECKED_PLAN if checked else PACKET_PLAN
    schema = ONE_LINE_SCHEMA if one_line else CHECKED_SCHEMA if checked else PACKET_SCHEMA
    messages = [{"role": "system", "content": system}, {"role": "user", "content": ticket}]
    message = local_llm.chat_messages(messages, json_schema=schema)
    pieces = read_plan(message["content"], ticket, one_line)
    if not checked:
        return pieces, []
    errors = contract_errors(pieces)
    if errors:  # one retry, told exactly what doesn't match (lesson 16: errors go back to the model)
        messages += [message, {"role": "user", "content": "Your plan doesn't hold together:\n" + "\n".join(errors)
                               + "\nFix it and send the whole plan again."}]
        pieces = read_plan(local_llm.chat_messages(messages, json_schema=schema)["content"], ticket, one_line)
    return pieces, errors


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().strip("\"'.,").lower()


def quote_is_real(quote: str, ticket: str) -> bool:
    """The planner's quote must really be in the message. A paraphrase is a summary, and summaries drop things."""
    return bool(normalise(quote)) and normalise(quote) in normalise(ticket)


# ---------- handing a piece over, and what comes back ----------

RESULT_SCHEMA = {
    "type": "object",
    "properties": {"outcome": {"type": "string", "enum": OUTCOMES},
                   "facts": {"type": "array", "items": {"type": "string"}},
                   "tell_customer": {"type": "string"}},
    "required": ["outcome", "facts", "tell_customer"],
}

def result_schema(piece: dict) -> dict:
    schema = json.loads(json.dumps(RESULT_SCHEMA))
    if "kind" in piece:
        schema["properties"]["outcome"]["enum"] = KINDS[piece["kind"]]
    return schema


RESULT_FORMAT = """Now report back to your coordinator in this exact format.
outcome: "yes" or "no" if your task was a check, "done" or "refused" if it was an action.
facts: each fact you found, one short line each, only from your tools and pages.
tell_customer: one or two sentences the coordinator can put in the reply."""


def packet_text(piece: dict, earlier: dict | None, mode: str) -> str:
    lines = [f"Task: {piece['task']}"]
    if piece["quote"]:
        lines.append(f'Customer\'s own words: "{piece["quote"]}"')
    if piece["order_ids"]:
        lines.append(f"Orders: {', '.join(piece['order_ids'])}")
    if earlier and mode == "packets":  # free text: the worker decides whether its condition is met
        lines.append(f"This piece depends on piece {earlier['number']}. Do it only if piece {earlier['number']}'s "
                     f"outcome was \"{piece['run_if']}\". If it wasn't, do nothing and say so.\n"
                     f"Piece {earlier['number']}'s report:\n{earlier['report']}")
    if piece.get("kind") == "check":
        lines.append("This piece is a check. Answer it with check_order, and report yes or no.")
    if earlier and mode in TYPED:  # code already decided it runs; it gets the facts it depends on
        lines.append(f"Piece {earlier['number']} found:\n{earlier['report']}")
    lines.append("Do only this piece. Don't act on anything else.")
    return "\n".join(lines)


TYPED = ("packets_typed", "packets_checked")


def outcome_from_tools(log: list[dict]) -> str | None:
    """For an action, the outcome comes from the tool, not from what the model says about it.
    The same for a check answered with check_order."""
    checks = [c for c in log if c["tool"] == "check_order" and "answer" in c["result"]]
    if checks and not any(c["tool"] in ACTIONS for c in log):
        return checks[-1]["result"]["answer"]
    acted = [c for c in log if c["tool"] in ACTIONS]
    if not acted:
        return None
    return "done" if "ok" in acted[-1]["result"] else "refused"


def run_piece(piece: dict, earlier: dict | None, shop: Shop, mode: str) -> dict:
    w = WORKERS[piece["worker"]]
    user = piece["task"] if mode == "one_liners" else packet_text(piece, earlier, mode)
    tools = w["tools"] + [CHECK_ORDER] if mode == "packets_checked" else w["tools"]
    messages, log = run_tool_loop(worker_system(piece["worker"]), user, tools, shop)
    if mode not in TYPED:
        return {**piece, "given": user, "report": messages[-1].get("content", "").strip(), "log": log}
    messages.append({"role": "user", "content": RESULT_FORMAT})
    typed = json.loads(local_llm.chat_messages(messages, json_schema=result_schema(piece))["content"])
    typed["outcome"] = outcome_from_tools(log) or typed["outcome"]
    return {**piece, "given": user, "result": typed, "report": json.dumps(typed, ensure_ascii=False), "log": log}


def condition_met(piece: dict, earlier: dict) -> bool:
    return earlier["result"]["outcome"] == piece["run_if"]


def run_pieces(pieces: list[dict], shop: Shop, mode: str) -> list[dict]:
    """Pieces that wait for nothing run at the same time. A waiting piece runs after the piece it waits for."""
    done: dict[int, dict] = {}
    waiting = list(pieces)
    while waiting:
        ready = [p for p in waiting if p["waits_for"] == 0 or p["waits_for"] in done]
        waiting = [p for p in waiting if p not in ready]
        to_run = []
        for p in ready:
            earlier = done.get(p["waits_for"])
            if earlier and mode in TYPED and not condition_met(p, earlier):
                done[p["number"]] = {**p, "skipped": f"piece {earlier['number']} came back "
                                                     f"\"{earlier['result']['outcome']}\", not \"{p['run_if']}\"",
                                     "report": "", "log": [], "result": {"outcome": "skipped"}}
            else:
                to_run.append((p, earlier))
        with ThreadPoolExecutor(max_workers=max(1, len(to_run))) as pool:
            for result in pool.map(lambda pe: run_piece(pe[0], pe[1], shop, mode), to_run):
                done[result["number"]] = result
    return [done[p["number"]] for p in pieces]


# ---------- the coordinator writes one reply ----------

SYNTH = f"""You are the support agent for an online shop. Today is {TODAY}. Your workers have handled the pieces of
the customer's message. Write one short reply to the customer that answers everything they asked, using only what
the workers reported and the tool calls that really ran. Don't add facts nobody reported. If a piece was skipped
because its condition wasn't met, don't tell the customer it was done."""


def report_for(piece: dict) -> str:
    head = f"[piece {piece['number']}, {piece['worker']}] {piece['task']}"
    if piece.get("skipped"):
        return f"{head}\nSKIPPED by code: {piece['skipped']}"
    calls = "\n".join(f"  {c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) -> "
                      f"{json.dumps(c['result'], ensure_ascii=False)}" for c in piece["log"]) or "  (none)"
    return f"{head}\nreport: {piece['report']}\ntool calls that really ran:\n{calls}"


def handle(ticket: str, shop: Shop, mode: str) -> dict:
    pieces, contract = plan(ticket, mode)
    results = run_pieces(pieces, shop, mode)
    report = "\n\n".join(report_for(r) for r in results)
    message = local_llm.chat_messages([
        {"role": "system", "content": SYNTH},
        {"role": "user", "content": f"Customer's message:\n{ticket}\n\nWhat your workers reported:\n{report}"}])
    return {"reply": message["content"].strip(), "pieces": results, "contract_errors": contract}
