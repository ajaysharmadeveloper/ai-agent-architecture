"""Five ways to answer a customer from the help centre, from "search once" to "the agent decides".

    one_search   lesson 18's pipeline: search once with the customer's own words, top 3, answer
    fetch_more   the same single search, but hand the model 6 chunks instead of 3
    rewrite      the model rewrites the question into a search query first, then one search
    plan         query planning: the model splits the question into sub-questions, one search each
    agent        the agent loop: the model gets a search tool and decides what to search, how many
                 times, and when it has enough (at most MAX_SEARCHES searches)
    agent_check  the same loop, plus one check before it may answer: list every fact the answer needs and
                 the search result that states it, and search for anything that isn't there yet

Try it:
    python agentic.py "How long is the warranty on the headphone that comes with a hard carry case?"
"""
import json
import re
import sys
import time

import local_llm
from chunking import heading_chunks, load_docs
from search import KeywordIndex, VectorIndex, fuse

TOP_K = 3
CANDIDATES = 10
MAX_SEARCHES = 4

ANSWER_SYSTEM = (
    "You are the support assistant for an online shop. Answer the customer's question using only the "
    "help-centre passages you are given. If the passages don't contain the answer, say you don't know. "
    "Answer in one or two sentences."
)

REWRITE_SYSTEM = (
    "You turn a customer's message into one short search query for the shop's help centre. "
    "Reply with the query only, no quotes, no explanation."
)

PLAN_SYSTEM = (
    "You plan searches over an online shop's help centre. Break the customer's question into the smallest "
    "set of separate things you need to look up, at most 3. Each one is a short search query. "
    'Reply with JSON only, in this shape: {"searches": ["first query", "second query"]}'
)

AGENT_SYSTEM = (
    "You are the support assistant for an online shop. You can search the shop's help centre with the "
    "search_help_centre tool, as many times as you need. A question can need more than one search: if "
    "the first result names a product, a code or a rule you need to know more about, search again for "
    "that. Answer only from what the searches returned. If they don't contain the answer, say you don't "
    "know. When you have enough, answer in one or two sentences."
)

SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_help_centre",
        "description": "Search the shop's help centre. Returns the 3 most relevant sections.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "What to look up, in a few words"}},
            "required": ["query"],
        },
    },
}


class HelpCentre:
    """Lesson 18's index: one chunk per section, meaning search + keyword search, merged with RRF."""

    def __init__(self, embed=local_llm.embed):
        self.chunks = heading_chunks(load_docs())
        self.vectors = VectorIndex(self.chunks, embed)
        self.keywords = KeywordIndex(self.chunks)

    def search(self, query: str, k: int = TOP_K) -> list[int]:
        both = [self.vectors.search(query, CANDIDATES), self.keywords.search(query, CANDIDATES)]
        return fuse(both, k)

    def passages(self, found: list[int]) -> str:
        return "\n\n".join(f"[{self.chunks[i].chunk_id}] {self.chunks[i].text}" for i in found)


class Trace:
    """What one answer cost: every search query, every chunk read, model calls, tokens and seconds."""

    def __init__(self):
        self.searches: list[str] = []
        self.found: list[int] = []
        self.model_calls = 0
        self.prompt_tokens = 0
        self.started = time.time()

    def searched(self, query: str, found: list[int]):
        self.searches.append(query)
        self.found += [i for i in found if i not in self.found]

    def called(self, prompt_tokens: int):
        self.model_calls += 1
        self.prompt_tokens += prompt_tokens

    def result(self, answer: str, help_centre: HelpCentre) -> dict:
        return {
            "answer": answer,
            "searches": self.searches,
            "chunks": [help_centre.chunks[i].chunk_id for i in self.found],
            "texts": [help_centre.chunks[i].text for i in self.found],
            "model_calls": self.model_calls,
            "prompt_tokens": self.prompt_tokens,
            "seconds": round(time.time() - self.started, 2),
        }


def _answer(help_centre: HelpCentre, question: str, trace: Trace, chat) -> dict:
    reply = chat(ANSWER_SYSTEM, f"Help-centre passages:\n\n{help_centre.passages(trace.found)}\n\nCustomer question: {question}")
    trace.called(reply["prompt_tokens"])
    return trace.result(reply["text"], help_centre)


def one_search(help_centre: HelpCentre, question: str, chat=local_llm.chat) -> dict:
    trace = Trace()
    trace.searched(question, help_centre.search(question))
    return _answer(help_centre, question, trace, chat)


def fetch_more(help_centre: HelpCentre, question: str, chat=local_llm.chat) -> dict:
    trace = Trace()
    trace.searched(question, help_centre.search(question, k=2 * TOP_K))
    return _answer(help_centre, question, trace, chat)


def rewrite(help_centre: HelpCentre, question: str, chat=local_llm.chat) -> dict:
    trace = Trace()
    reply = chat(REWRITE_SYSTEM, question)
    trace.called(reply["prompt_tokens"])
    query = reply["text"].strip().strip('"').splitlines()[0]
    trace.searched(query, help_centre.search(query))
    return _answer(help_centre, question, trace, chat)


def parse_plan(text: str) -> list[str]:
    """The planner's JSON, read strictly. A plan we can't read is an error, not a silent fallback."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"the planner did not reply with JSON: {text!r}")
    searches = json.loads(match.group())["searches"]
    if not searches or not all(isinstance(s, str) and s.strip() for s in searches):
        raise ValueError(f"the plan has no usable searches: {text!r}")
    return [s.strip() for s in searches[:3]]


def plan(help_centre: HelpCentre, question: str, chat=local_llm.chat) -> dict:
    trace = Trace()
    reply = chat(PLAN_SYSTEM, question)
    trace.called(reply["prompt_tokens"])
    for query in parse_plan(reply["text"]):
        trace.searched(query, help_centre.search(query))
    return _answer(help_centre, question, trace, chat)


def agent(help_centre: HelpCentre, question: str, chat_messages=local_llm.chat_messages) -> dict:
    """The loop: the model either calls the search tool or answers. Each search result goes back into
    the conversation, so the next search can use what the last one found (that is the multi-hop part)."""
    trace = Trace()
    messages = [{"role": "system", "content": AGENT_SYSTEM}, {"role": "user", "content": question}]
    while True:
        tools = [SEARCH_TOOL] if len(trace.searches) < MAX_SEARCHES else None   # out of searches: must answer
        turn = chat_messages(messages, tools)
        trace.called(turn["prompt_tokens"])
        message = turn["message"]
        calls = message.get("tool_calls") or []
        if not calls:
            return trace.result(message["content"].strip(), help_centre)
        messages.append(message)
        for call in calls:
            query = call["function"]["arguments"]["query"]
            found = help_centre.search(query) if len(trace.searches) < MAX_SEARCHES else []
            trace.searched(query, found)
            messages.append({"role": "tool", "tool_name": "search_help_centre",
                             "content": help_centre.passages(found) or "No more searches allowed. Answer now."})


CHECK_PROMPT = (
    "Before you answer, check your work. List every fact your answer needs, and next to each one, the "
    "section id of the search result that states it. If any fact is not stated in a search result, don't "
    "guess: call the search tool for it now. If every fact is covered, give the final answer in one or two sentences."
)


def agent_check(help_centre: HelpCentre, question: str, chat_messages=local_llm.chat_messages) -> dict:
    """The agent loop with one forced check. The first time the model tries to answer, the answer is held
    back and the model is asked which search result states each fact. It either searches again or answers."""
    trace = Trace()
    messages = [{"role": "system", "content": AGENT_SYSTEM}, {"role": "user", "content": question}]
    checked = False
    while True:
        tools = [SEARCH_TOOL] if len(trace.searches) < MAX_SEARCHES else None
        turn = chat_messages(messages, tools)
        trace.called(turn["prompt_tokens"])
        message = turn["message"]
        calls = message.get("tool_calls") or []
        if not calls:
            if checked or tools is None:
                return trace.result(message["content"].strip(), help_centre)
            checked = True
            messages += [message, {"role": "user", "content": CHECK_PROMPT}]
            continue
        messages.append(message)
        for call in calls:
            query = call["function"]["arguments"]["query"]
            found = help_centre.search(query) if len(trace.searches) < MAX_SEARCHES else []
            trace.searched(query, found)
            messages.append({"role": "tool", "tool_name": "search_help_centre",
                             "content": help_centre.passages(found) or "No more searches allowed. Answer now."})


STRATEGIES = {"one_search": one_search, "fetch_more": fetch_more, "rewrite": rewrite, "plan": plan, "agent": agent, "agent_check": agent_check}


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "How long is the warranty on the headphone that comes with a hard carry case?"
    help_centre = HelpCentre()
    print(f"indexed {len(help_centre.chunks)} sections\nquestion: {question}\n")
    for name in ("one_search", "agent", "agent_check"):
        r = STRATEGIES[name](help_centre, question)
        print(f"── {name}")
        for n, q in enumerate(r["searches"], start=1):
            print(f"   search {n}: {q}")
        print(f"   read: {', '.join(r['chunks'])}")
        print(f"   {r['model_calls']} model calls, {r['prompt_tokens']} tokens read, {r['seconds']} s")
        print(f"   answer: {r['answer']}\n")
