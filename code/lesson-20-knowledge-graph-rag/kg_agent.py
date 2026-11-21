"""Four ways to answer, from plain vector RAG to graph + vector together.

    rag           lesson 18's pipeline over the help centre AND the parts wiki: one hybrid search, top 3
    rag_top10     the same search, but the model reads the top 10 sections
    graph         an agent that walks the graph itself, one lookup at a time (no text search)
    hybrid        the same walking agent, plus the text search
    graph_query   the model picks ONE named query (products affected by a supplier...); the code walks the hops
    hybrid_query  the named queries plus the text search, and the model picks per question
    both          the top 3 text passages are ALWAYS in the prompt, and the named queries are offered on top

Try it:
    python graph.py                                       # build graph.json first (one model call per section)
    python kg_agent.py "Which products use the LC-500 battery cell?"
"""
import json
import sys
import time

import local_llm
from chunking import heading_chunks, load_docs
from graph import GRAPH_FILE, WIKI_DIR, Graph, reviewed
from search import KeywordIndex, VectorIndex, fuse

TOP_K = 3
CANDIDATES = 10
MAX_STEPS = 6

ANSWER_SYSTEM = (
    "You are the support and operations assistant for an online shop. Answer using only the passages you "
    "are given. If they don't contain the answer, say you don't know. When the answer is a list, name every "
    "item. Answer in one or two sentences."
)

AGENT_SYSTEM = (
    "You are the support and operations assistant for an online shop. Answer only from what your tools "
    "return. {tools_line} When the answer is a list, name every item, and only those. If the tools don't give "
    "you the answer, say you don't know. Answer in one or two sentences."
)
GRAPH_LINE = ("The parts graph knows which product uses which part and which supplier makes which part. "
              "Part codes look like LC-500, BT-53, UC-2. Chain lookups when you need to, for example "
              "supplier, then its parts, then the products that use them.")
SEARCH_LINE = "The text search finds help-centre and wiki paragraphs, for policies, codes and product facts."


def _tool(name, description, params):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {p: {"type": "string", "description": d} for p, d in params.items()},
        "required": list(params)}}}


GRAPH_TOOLS = [
    _tool("list_products", "Every product in the parts graph.", {}),
    _tool("parts_of", "The parts a product is built with, each with its kind (battery cell, driver...).", {"product": "A product name, like AX-220 Pro"}),
    _tool("products_using", "Every product that uses a part.", {"part": "A part code, like LC-500"}),
    _tool("parts_made_by", "Every part a supplier makes, each with its kind.", {"supplier": "A supplier name, like Volta Cells"}),
    _tool("suppliers_of", "The supplier that makes a part.", {"part": "A part code, like LC-500"}),
]
# Named queries: each one is a whole multi-hop question, answered by code walking the graph. The model only picks one
# and fills in its arguments, so it never has to guess a part code or chain lookups itself.
QUERY_TOOLS = [
    _tool("products_using_part", "Every product that uses one part.", {"part": "A part code, like LC-500"}),
    _tool("products_using_all_parts", "Every product that uses ALL of these parts.", {"parts": "Part codes, comma separated, like NC-9, LC-500"}),
    _tool("products_affected_by_supplier", "Every product that contains at least one part the supplier makes.", {"supplier": "A supplier name, like Volta Cells"}),
    _tool("suppliers_of_product", "Every supplier a product depends on, through all of its parts.", {"product": "A product name, like AX-220 Pro"}),
    _tool("supplier_of_part_kind_in_product", "Who makes one kind of part inside one product.", {"product": "A product name", "kind": "A kind of part, like battery, driver, Bluetooth"}),
    _tool("products_without_part_kind", "Every product that has NO part of this kind.", {"kind": "A kind of part, like battery"}),
    _tool("parts_of_product", "The parts a product is built with, each with its kind.", {"product": "A product name"}),
]
QUERY_LINE = ("The parts graph answers whole questions about products, parts and suppliers. Pick the ONE named query "
              "that matches the question and fill in its arguments from the question's own words.")

SEARCH_TOOL = _tool("search_text", "Search the help centre and the parts wiki. Returns the 3 most relevant sections.",
                    {"query": "What to look up, in a few words"})


class Knowledge:
    def __init__(self, embed=local_llm.embed, graph: Graph | None = None, review: bool = False):
        docs = load_docs() | load_docs(WIKI_DIR)
        self.chunks = heading_chunks(docs)
        self.vectors = VectorIndex(self.chunks, embed)
        self.keywords = KeywordIndex(self.chunks)
        edges = json.loads(GRAPH_FILE.read_text())["edges"]
        self.graph = graph if graph is not None else Graph(reviewed(edges) if review else edges)

    def search(self, query: str, k: int = TOP_K) -> list[int]:
        return fuse([self.vectors.search(query, CANDIDATES), self.keywords.search(query, CANDIDATES)], k)

    def passages(self, found: list[int]) -> str:
        return "\n\n".join(f"[{self.chunks[i].chunk_id}] {self.chunks[i].text}" for i in found)

    def call(self, name: str, args: dict) -> str:
        g = self.graph
        if name in QUERIES:
            return json.dumps(QUERIES[name](g, args))
        if name == "search_text":
            return self.passages(self.search(args["query"]))
        if name == "list_products":
            return json.dumps(g.products())
        arg = next(iter(args.values()))
        if name in ("parts_of", "parts_made_by"):
            parts = g.parts_of(arg) if name == "parts_of" else g.parts_made_by(arg)
            return json.dumps([{"part": p, "kind": g.kind_of(p)} for p in parts])
        lookup = {"products_using": g.products_using, "suppliers_of": g.suppliers_of}[name]
        return json.dumps(lookup(arg))


def _split(text: str) -> list[str]:
    return [x.strip() for x in text.split(",") if x.strip()]


QUERIES = {
    "products_using_part": lambda g, a: g.products_using(a["part"]),
    "products_using_all_parts": lambda g, a: sorted(set.intersection(*[set(g.products_using(p)) for p in _split(a["parts"])])),
    "products_affected_by_supplier": lambda g, a: sorted({p for part in g.parts_made_by(a["supplier"]) for p in g.products_using(part)}),
    "suppliers_of_product": lambda g, a: sorted({s for part in g.parts_of(a["product"]) for s in g.suppliers_of(part)}),
    "supplier_of_part_kind_in_product": lambda g, a: sorted({s for part in g.parts_of_kind(a["product"], a["kind"]) for s in g.suppliers_of(part)}),
    "products_without_part_kind": lambda g, a: [p for p in g.products() if not g.parts_of_kind(p, a["kind"])],
    "parts_of_product": lambda g, a: [{"part": p, "kind": g.kind_of(p)} for p in g.parts_of(a["product"])],
}


def _done(answer, steps, calls, tokens, started):
    return {"answer": answer, "steps": steps, "model_calls": calls, "prompt_tokens": tokens,
            "seconds": round(time.time() - started, 2)}


def rag(kb: Knowledge, question: str, k: int = TOP_K, chat=local_llm.chat) -> dict:
    started = time.time()
    found = kb.search(question, k)
    reply = chat(ANSWER_SYSTEM, f"Passages:\n\n{kb.passages(found)}\n\nQuestion: {question}")
    return _done(reply["text"], [f"search: {question}"] + [f"read {kb.chunks[i].chunk_id}" for i in found],
                 1, reply["prompt_tokens"], started)


def rag_top10(kb, question, chat=local_llm.chat):
    return rag(kb, question, 10, chat)


def _agent(kb: Knowledge, question: str, tools: list, tools_line: str, chat_messages, context: list[int] | None = None) -> dict:
    started = time.time()
    user = question if context is None else f"Passages from the help centre and wiki:\n\n{kb.passages(context)}\n\nQuestion: {question}"
    messages = [{"role": "system", "content": AGENT_SYSTEM.format(tools_line=tools_line)},
                {"role": "user", "content": user}]
    steps = [] if context is None else [f"read {kb.chunks[i].chunk_id}" for i in context]
    calls, tokens = 0, 0
    while True:
        lookups = sum(1 for x in steps if not x.startswith("read "))
        turn = chat_messages(messages, tools if lookups < MAX_STEPS else None)
        calls, tokens = calls + 1, tokens + turn["prompt_tokens"]
        message = turn["message"]
        if not message.get("tool_calls"):
            return _done(message["content"].strip(), steps, calls, tokens, started)
        messages.append(message)
        for call in message["tool_calls"]:
            name, args = call["function"]["name"], call["function"]["arguments"]
            result = kb.call(name, args)
            steps.append(f"{name}({', '.join(str(v) for v in args.values())}) -> {result[:120]}")
            messages.append({"role": "tool", "tool_name": name, "content": result})


def graph(kb, question, chat_messages=local_llm.chat_messages):
    return _agent(kb, question, GRAPH_TOOLS, GRAPH_LINE, chat_messages)


def hybrid(kb, question, chat_messages=local_llm.chat_messages):
    return _agent(kb, question, GRAPH_TOOLS + [SEARCH_TOOL], GRAPH_LINE + " " + SEARCH_LINE, chat_messages)


def graph_query(kb, question, chat_messages=local_llm.chat_messages):
    return _agent(kb, question, QUERY_TOOLS, QUERY_LINE, chat_messages)


def hybrid_query(kb, question, chat_messages=local_llm.chat_messages):
    return _agent(kb, question, QUERY_TOOLS + [SEARCH_TOOL], QUERY_LINE + " " + SEARCH_LINE, chat_messages)


BOTH_LINE = (QUERY_LINE + " Passages are given with the question: answer from them when they hold the answer, and "
             "use a named query when the question is about which products, parts or suppliers are connected.")


def both(kb, question, chat_messages=local_llm.chat_messages):
    return _agent(kb, question, QUERY_TOOLS, BOTH_LINE, chat_messages, context=kb.search(question))


STRATEGIES = {"rag": rag, "rag_top10": rag_top10, "graph": graph, "hybrid": hybrid,
              "graph_query": graph_query, "hybrid_query": hybrid_query, "both": both}

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "Which products use the LC-500 battery cell?"
    kb = Knowledge()
    print(f"indexed {len(kb.chunks)} sections, graph has {len(kb.graph.edges)} edges\nquestion: {question}\n")
    for name in ("rag", "hybrid"):
        r = STRATEGIES[name](kb, question)
        print(f"── {name}")
        for s in r["steps"]:
            print(f"   {s}")
        print(f"   {r['model_calls']} model calls, {r['prompt_tokens']} tokens read, {r['seconds']} s")
        print(f"   answer: {r['answer']}\n")
