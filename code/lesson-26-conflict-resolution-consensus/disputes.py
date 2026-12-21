"""Three specialists read the same customer message and propose what the shop should do. When they disagree, five
ways to settle it:

coordinator: the coordinator reads the three proposals and picks one. This is what most people build first.
vote:        majority wins. If all three disagree, nobody has a majority, and the tie goes to a team lead.
debate:      every specialist reads the others' proposals and reasons, then keeps or changes its own. Rounds repeat
             until all three agree, at most MAX_ROUNDS times. No agreement by then goes to a team lead.
judge:       a separate agent decides. It gets every specialist's page, the same tools, the three proposals and the
             tool calls behind them, and is told to decide from the pages and the order facts, not from how many
             agree. When a page says a person must decide, it sends the case to a team lead.
ladder:      the cheap step first. If all three agree, that's the decision and nothing else runs. Only a real
             disagreement goes to the judge, and the judge can still send it to a team lead.

All five start from the same three first-round proposals, so the only thing that changes is how the conflict is
settled.
"""
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import local_llm
from messages import DECISIONS
from shop import PAGES, TODAY, TOOLS, Shop

MAX_TURNS = 6    # tool-loop turns for one agent
MAX_ROUNDS = 6   # debate rounds before we stop it (lesson 29 owns limits like this in general)

SPECIALISTS = {
    "refunds": {"job": "refunds: whether an order can be refunded and how", "pages": ["returns-and-refunds"]},
    "warranty": {"job": "warranty: what is covered, for how long, and how to claim", "pages": ["warranty"]},
    "exchanges": {"job": "exchanges: whether an item can be swapped for another size, and how", "pages": ["exchanges"]},
}

DECISION_HELP = """Propose exactly one decision:
- refund: the shop refunds the order
- warranty_claim: the customer claims under the warranty (repair or replacement)
- exchange: the item is swapped for another size
- team_lead: a person has to decide this, so it goes to a team lead
- decline: nothing the shop's rules allow fits what the customer asked"""

PROPOSAL_SCHEMA = {
    "type": "object",
    "properties": {"decision": {"type": "string", "enum": DECISIONS}, "reason": {"type": "string"}},
    "required": ["decision", "reason"],
}

PROPOSAL_FORMAT = f"""{DECISION_HELP}
Reply in this format: decision, then reason, one or two sentences that name the rule and the order facts you used."""


def pages_text(names: list[str]) -> str:
    return "\n\n".join(f"# {name}\n{PAGES[name]}" for name in names)


def specialist_system(name: str) -> str:
    s = SPECIALISTS[name]
    return f"""You are the {name} specialist for an online shop. Today is {TODAY}. You know about {s['job']}.
Read the customer's message. Look up the order with get_order, and answer every time window with check_order, never
with your own date maths. Then say what the shop should do for this customer. Never invent a fact.

{pages_text(s['pages'])}"""


def run_tool_loop(messages: list[dict], shop: Shop) -> list[dict]:
    """The agent loop from lesson 1. Returns the log of every tool call that really ran."""
    log = []
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=TOOLS)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return log
        for call in calls:
            name, args = call["function"]["name"], call["function"]["arguments"]
            result = shop.call(name, args)
            log.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result, ensure_ascii=False)})
    return log


def ask_for_decision(messages: list[dict], instruction: str) -> dict:
    messages.append({"role": "user", "content": instruction})
    message = local_llm.chat_messages(messages, json_schema=PROPOSAL_SCHEMA)
    messages.append(message)
    return json.loads(message["content"])


def propose(name: str, text: str, shop: Shop) -> dict:
    """One specialist's first proposal. Its conversation is kept, so a debate can carry on from it."""
    messages = [{"role": "system", "content": specialist_system(name)}, {"role": "user", "content": text}]
    log = run_tool_loop(messages, shop)
    proposal = ask_for_decision(messages, PROPOSAL_FORMAT)
    return {"name": name, **proposal, "log": log, "messages": messages}


def first_round(text: str, shop: Shop) -> list[dict]:
    """The three specialists read the message at the same time."""
    with ThreadPoolExecutor(max_workers=len(SPECIALISTS)) as pool:
        return list(pool.map(lambda name: propose(name, text, shop), SPECIALISTS))


def proposals_text(proposals: list[dict], skip: str | None = None) -> str:
    return "\n".join(f"- {p['name']}: {p['decision']}. {p['reason']}" for p in proposals if p["name"] != skip)


def calls_text(proposals: list[dict]) -> str:
    lines = []
    for p in proposals:
        for c in p["log"]:
            lines.append(f"- {p['name']}: {c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) -> "
                         f"{json.dumps(c['result'], ensure_ascii=False)}")
    return "\n".join(lines) or "(none)"


# ---------- the five ways to settle it ----------

COORDINATOR = f"""You coordinate three support specialists for an online shop: refunds, warranty and exchanges. They
have each read the customer's message and proposed what the shop should do. Decide what the shop does.
{DECISION_HELP}
Reply in this format: decision, then reason in one or two sentences."""


def settle_by_coordinator(text: str, proposals: list[dict], shop: Shop) -> dict:
    messages = [{"role": "system", "content": COORDINATOR},
                {"role": "user", "content": f"Customer's message:\n{text}\n\nProposals:\n{proposals_text(proposals)}"}]
    message = local_llm.chat_messages(messages, json_schema=PROPOSAL_SCHEMA)
    return json.loads(message["content"])


def settle_by_vote(text: str, proposals: list[dict], shop: Shop) -> dict:
    counts = Counter(p["decision"] for p in proposals)
    decision, votes = counts.most_common(1)[0]
    if votes * 2 <= len(proposals):  # no majority: a tie goes to a person, never to whoever spoke first
        return {"decision": "team_lead", "reason": f"no majority: {dict(counts)}", "votes": dict(counts)}
    return {"decision": decision, "reason": f"{votes} of {len(proposals)} votes", "votes": dict(counts)}


def settle_by_debate(text: str, proposals: list[dict], shop: Shop) -> dict:
    """Every round, each specialist reads the others' latest proposals and keeps or changes its own."""
    rounds = [[{"name": p["name"], "decision": p["decision"], "reason": p["reason"]} for p in proposals]]
    current = [{**p, "messages": list(p["messages"])} for p in proposals]  # the first round stays untouched
    while len({p["decision"] for p in current}) > 1 and len(rounds) <= MAX_ROUNDS:
        def revise(p):
            others = proposals_text(current, skip=p["name"])
            instruction = (f"The other specialists proposed:\n{others}\n\nRead their reasons. If one of them shows "
                           f"your proposal is wrong, change it. If not, keep it.\n{PROPOSAL_FORMAT}")
            return {**p, **ask_for_decision(p["messages"], instruction)}
        with ThreadPoolExecutor(max_workers=len(current)) as pool:
            current = list(pool.map(revise, current))
        rounds.append([{"name": p["name"], "decision": p["decision"], "reason": p["reason"]} for p in current])
    agreed = len({p["decision"] for p in current}) == 1
    if not agreed:
        return {"decision": "team_lead", "reason": f"no agreement after {len(rounds) - 1} rounds",
                "rounds": rounds, "agreed": False}
    return {"decision": current[0]["decision"], "reason": current[0]["reason"], "rounds": rounds, "agreed": True}


JUDGE = f"""You are the judge for an online shop's support team. Today is {TODAY}. Three specialists, refunds,
warranty and exchanges, have proposed what the shop should do for a customer, and they may disagree. Decide.
Rules:
- Decide from the help pages below and the order facts. Check any window yourself with check_order.
- Don't count how many specialists agree, and don't side with whoever sounds most sure. Each specialist only knows
  its own page, so a proposal can be right for that page and wrong for this customer.
- What the customer asked for matters when the pages give them a choice.
- If a page says a person has to decide, choose team_lead. Don't decide it yourself.
{DECISION_HELP}

{pages_text(['returns-and-refunds', 'warranty', 'exchanges'])}"""


def settle_by_judge(text: str, proposals: list[dict], shop: Shop) -> dict:
    messages = [{"role": "system", "content": JUDGE},
                {"role": "user", "content": f"Customer's message:\n{text}\n\nProposals:\n{proposals_text(proposals)}"
                                            f"\n\nTool calls the specialists really made:\n{calls_text(proposals)}"}]
    log = run_tool_loop(messages, shop)
    return {**ask_for_decision(messages, "Now give your decision.\nReply in this format: decision, then reason in "
                                         "one or two sentences that name the rule and the order facts you used."),
            "log": log}


def settle_by_ladder(text: str, proposals: list[dict], shop: Shop) -> dict:
    decisions = {p["decision"] for p in proposals}
    if len(decisions) == 1:
        return {"decision": decisions.pop(), "reason": "all three agreed, so the judge didn't run", "judged": False}
    return {**settle_by_judge(text, proposals, shop), "judged": True}


SETTLE = {"coordinator": settle_by_coordinator, "vote": settle_by_vote,
          "debate": settle_by_debate, "judge": settle_by_judge, "ladder": settle_by_ladder}
