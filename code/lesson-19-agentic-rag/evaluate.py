"""Run every strategy on the same questions and print what each one cost.

    python evaluate.py                 # all six strategies on the 14 multi-hop questions,
                                       # then one search vs the two agents on lesson 18's 22 single-hop questions
    python evaluate.py --only=agent    # one strategy, multi-hop only

For every answer: did the chunks it read contain every needed fact ("found"), was the reply right, and
both ("right AND found": a right answer the model could not have read is a lucky guess),
how many searches and model calls it took, how many tokens the model read in total, and how long it took.
Every reply is printed so you can judge it yourself. Every summary line is computed, nothing typed in.
"""
import sys

from agentic import STRATEGIES, HelpCentre
from questions import MULTI_HOP, SINGLE_HOP, is_right


def run(help_centre, name, questions, facts_of, right_of):
    rows = []
    for n, q in enumerate(questions, start=1):
        r = STRATEGIES[name](help_centre, q["q"])
        found = all(any(f in t for t in r["texts"]) for f in facts_of(q))
        ok = right_of(r["answer"], q)
        rows.append({**r, "found": found, "right": ok})
        print(f"  Q{n:<2} {'RIGHT' if ok else 'WRONG'}  found={'yes' if found else 'no '}  "
              f"searches={len(r['searches'])} calls={r['model_calls']} tokens={r['prompt_tokens']} {r['seconds']}s")
        for s in r["searches"]:
            print(f"        search: {s}")
        print(f"        read: {', '.join(r['chunks'])}")
        print(f"        answer: {r['answer']}")
    return rows


def summary(label, rows, total):
    n = len(rows)
    return (f"  {label:<34} right {sum(r['right'] for r in rows):>2}/{total}   found {sum(r['found'] for r in rows):>2}/{total}   "
            f"right AND found {sum(r['right'] and r['found'] for r in rows):>2}/{total}   "
            f"searches {sum(len(r['searches']) for r in rows) / n:.1f}   model calls {sum(r['model_calls'] for r in rows) / n:.1f}   "
            f"tokens {sum(r['prompt_tokens'] for r in rows) / n:>5.0f}   seconds {sum(r['seconds'] for r in rows) / n:.1f}")


if __name__ == "__main__":
    only = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")), None)
    help_centre = HelpCentre()
    print(f"indexed {len(help_centre.chunks)} sections\n")
    lines = []
    multi_facts = lambda q: q["facts"]
    for name in ([only] if only else list(STRATEGIES)):
        print(f"PART 1  {name}  on {len(MULTI_HOP)} multi-hop questions")
        rows = run(help_centre, name, MULTI_HOP, multi_facts, is_right)
        lines.append(summary(f"multi-hop  {name}", rows, len(MULTI_HOP)))
        print()
    if not only:
        single_facts = lambda q: [q["fact"]]
        single_right = lambda a, q: any(s.lower() in a.lower() for s in q["says"])
        for name in ("one_search", "agent", "agent_check"):
            print(f"PART 2  {name}  on {len(SINGLE_HOP)} single-hop questions (lesson 18's set)")
            rows = run(help_centre, name, SINGLE_HOP, single_facts, single_right)
            lines.append(summary(f"single-hop {name}", rows, len(SINGLE_HOP)))
            print()
    print("summary (searches, model calls, tokens and seconds are averages per question)")
    print("\n".join(lines))
