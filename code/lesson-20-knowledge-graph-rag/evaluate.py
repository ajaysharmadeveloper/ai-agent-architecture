"""Measure every strategy on the same questions.

    python graph.py      # first: extract graph.json from the wiki (and score the extraction)
    python evaluate.py   # then: 6 strategies x 12 relationship questions, and x 6 text questions
    python evaluate.py --reviewed --only=graph,hybrid,graph_query,hybrid_query   # the graph strategies again, on the graph after review.json

The graph the agents use is the one the MODEL extracted (graph.json), not the hand-written truth,
so any extraction mistake shows up in the answers. Every reply is printed. Every summary line is computed.
"""
import json

import sys

from graph import EDGE_PAGES, GRAPH_FILE, WIKI_DIR, check, reviewed, score
from chunking import load_docs
from kg_agent import STRATEGIES, Knowledge
from questions import RELATIONSHIP, TEXT, grade, text_right


def show(n, r, ok, extra=""):
    print(f"  Q{n:<2} {'RIGHT' if ok else 'WRONG'}{extra}  calls={r['model_calls']} tokens={r['prompt_tokens']} {r['seconds']}s")
    for s in r["steps"]:
        print(f"        {s}")
    print(f"        answer: {r['answer']}")


def line(label, rows, total):
    n = len(rows)
    named = f"   all named {sum(r['all_named'] for r in rows):>2}/{total}" if "all_named" in rows[0] else ""
    return (f"  {label:<26} right {sum(r['right'] for r in rows):>2}/{total}{named}   model calls "
            f"{sum(r['model_calls'] for r in rows) / n:.1f}   tokens {sum(r['prompt_tokens'] for r in rows) / n:>5.0f}   "
            f"seconds {sum(r['seconds'] for r in rows) / n:.1f}")


if __name__ == "__main__":
    review = "--reviewed" in sys.argv
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")), None)
    built = json.loads(GRAPH_FILE.read_text())
    edges = reviewed(built["edges"]) if review else built["edges"]
    s = score(edges)
    kb = Knowledge(review=review)
    print("graph: AFTER review.json" if review else "graph: as extracted (graph.json)")
    print(f"indexed {len(kb.chunks)} sections; graph.json: {s['extracted']} edges from {built['sections']} sections, "
          f"{s['right']} of {s['true']} true edges, {len(s['wrong'])} wrong, {len(s['missed'])} missed")
    problems = check(edges, "\n".join(load_docs(WIKI_DIR)[n] for n in EDGE_PAGES))
    print(f"graph check: {'OK' if not problems else '; '.join(problems)}\n")
    lines = []
    strategies = {k: v for k, v in STRATEGIES.items() if not only or k in only}
    for name, fn in strategies.items():
        print(f"PART 1  {name}  on {len(RELATIONSHIP)} relationship questions")
        rows = []
        for n, q in enumerate(RELATIONSHIP, start=1):
            r = fn(kb, q["q"])
            g = grade(r["answer"], q)
            rows.append({**r, **g})
            show(n, r, g["right"], f"  expected={q['expect']} named={g['named']}")
        lines.append(line(f"relationship {name}", rows, len(RELATIONSHIP)))
        print()
    for name, fn in strategies.items():
        print(f"PART 2  {name}  on {len(TEXT)} text questions")
        rows = []
        for n, q in enumerate(TEXT, start=1):
            r = fn(kb, q["q"])
            ok = text_right(r["answer"], q)
            rows.append({**r, "right": ok})
            show(n, r, ok)
        lines.append(line(f"text {name}", rows, len(TEXT)))
        print()
    print("summary (model calls, tokens and seconds are averages per question)")
    print("\n".join(lines))
