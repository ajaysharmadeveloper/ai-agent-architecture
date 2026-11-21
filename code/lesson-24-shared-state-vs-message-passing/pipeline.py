"""Four agents in a row handle one customer message: intake, investigator, resolver, writer.
The only thing that changes between the three versions is what each agent gets to read.

message_passing: each agent reads only the note the agent before it wrote, and writes a note for the next one.
shared_rewrite:  one shared notes document; each agent reads it, then rewrites the whole thing.
shared_append:   one shared workspace; the customer's message stays in it untouched, and each agent adds its own
                 section below. Everyone reads everything.
"""
import json

import local_llm
from shop import CHANGE_ADDRESS, GET_ORDER, PAGES, START_REFUND, TODAY, Shop

MAX_TURNS = 8
POLICY = "\n\n".join(f"# {name}\n{text}" for name, text in PAGES.items()
                     if name in ("warranty", "returns-and-refunds", "shipping-and-delivery", "exchanges"))

STAGES = [
    {"name": "intake", "tools": [], "pages": "",
     "job": "Read the customer's message and work out what they want: the order, the request, and anything they "
            "said about how it must be handled."},
    {"name": "investigator", "tools": [GET_ORDER], "pages": POLICY,
     "job": "Look up the order and check the shop's rules. Decide what the shop can and can't do for this request."},
    {"name": "resolver", "tools": [CHANGE_ADDRESS, START_REFUND], "pages": "",
     "job": "Take the action that was decided, if any: change an address or start a refund. Only act if the customer "
            "asked for exactly that action."},
    {"name": "writer", "tools": [], "pages": "",
     "job": "Write the final reply to the customer, in a few short sentences."},
]

NOTE = {
    "message_passing": "Write a short handoff note for the next agent. The next agent will see only your note.",
    "shared_rewrite": "Rewrite the shared notes document so it is up to date for the next agent. Your version replaces "
                      "the old one. Keep it short.",
    "shared_append": "Write your own section for the shared workspace: what you found and what you did. Don't repeat "
                     "what is already there.",
}


def run_stage(stage: dict, system: str, user: str, shop: Shop) -> str:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for _ in range(MAX_TURNS):
        message = local_llm.chat_messages(messages, tools=stage["tools"] or None)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return message.get("content", "").strip()
        for call in calls:
            name, args = call["function"]["name"], call["function"]["arguments"]
            messages.append({"role": "tool", "tool_name": name,
                             "content": json.dumps(shop.call(name, args), ensure_ascii=False)})
    return "(stopped: too many turns)"


def system_for(stage: dict, mode: str) -> str:
    last = stage["name"] == "writer"
    out = "Reply with only the message to the customer." if last else NOTE[mode]
    pages = f"\n\nShop rules:\n{stage['pages']}" if stage["pages"] else ""
    return f"You are the {stage['name']} agent in a support team. Today is {TODAY}. {stage['job']} {out}{pages}"


def run(ticket: str, shop: Shop, mode: str) -> dict:
    """Returns the final reply and what each agent was given to read (so we can see what survived each hop)."""
    note = f"Customer's message:\n{ticket}"      # message_passing / shared_rewrite: the one document passed on
    workspace = [f"## Customer's message (read only)\n{ticket}"]  # shared_append
    inputs, outputs = [], []
    for stage in STAGES:
        given = "\n\n".join(workspace) if mode == "shared_append" else note
        inputs.append(given)
        written = run_stage(stage, system_for(stage, mode), given, shop)
        outputs.append(written)
        if mode == "shared_append":
            workspace.append(f"## {stage['name']}\n{written}")
        else:
            note = written
    return {"reply": outputs[-1], "inputs": inputs, "outputs": outputs}
