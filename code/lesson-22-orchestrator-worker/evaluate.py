"""Run the twelve tickets through four designs on the local model and print the scoreboard.

    python evaluate.py              # all four designs (about half an hour on a laptop)
    python evaluate.py --only S2    # one ticket, handy while you change a prompt

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import sys
import time

import local_llm
from agents import orchestrator, single_agent
from shop import Shop
from tickets import TICKETS, grade

DESIGNS = {
    "single": lambda ticket, shop: single_agent(ticket, shop),
    "single_all_pages": lambda ticket, shop: single_agent(ticket, shop, all_pages=True),
    "orchestrator_v1": lambda ticket, shop: orchestrator(ticket, shop, evidence=False),
    "orchestrator": lambda ticket, shop: orchestrator(ticket, shop, evidence=True),
}


def run(tickets):
    summary = {}
    for design, fn in DESIGNS.items():
        print(f"\n===== {design} =====")
        totals = {"asks": 0, "right": 0, "tickets_all_right": 0, "calls": 0, "tokens": 0, "seconds": 0.0,
                  "multi_right": 0, "multi_asks": 0, "single_calls": 0, "single_tokens": 0, "single_seconds": 0.0}
        for t in tickets:
            shop = Shop()
            local_llm.reset_usage()
            start = time.time()
            out = fn(t["text"], shop)
            seconds = time.time() - start
            verdicts = grade(t, out["reply"], shop.actions)
            right = sum(ok for _, ok in verdicts)
            calls, tokens = local_llm.USAGE["calls"], local_llm.USAGE["prompt_tokens"]
            totals["asks"] += len(verdicts)
            totals["right"] += right
            totals["tickets_all_right"] += right == len(verdicts)
            totals["calls"] += calls
            totals["tokens"] += tokens
            totals["seconds"] += seconds
            if t["id"].startswith("T"):
                totals["multi_right"] += right
                totals["multi_asks"] += len(verdicts)
            else:
                totals["single_calls"] += calls
                totals["single_tokens"] += tokens
                totals["single_seconds"] += seconds
            print(f"\n[{t['id']}] {right}/{len(verdicts)} right · {calls} calls · {tokens} tokens · {seconds:.1f} s")
            print(f"  customer: {t['text']}")
            for task in out["tasks"]:
                print(f"  task -> {task['worker']}: {task['task']}")
                print(f"     worker says: {task['said']}")
                print(f"     tool calls: {[(c['tool'], c['args'].get('order_id')) for c in task['log']]}")
            print(f"  actions: {shop.actions}")
            print(f"  reply: {out['reply']}")
            for name, ok in verdicts:
                print(f"    {'RIGHT' if ok else 'MISSED'}  {name}")
        summary[design] = totals
    return summary


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    tickets = [t for t in TICKETS if only in (None, t["id"])]
    summary = run(tickets)
    print("\n===== SUMMARY =====")
    print("design              asks right   multi-part asks   tickets all right   calls   tokens   seconds   one-ask tickets: calls / tokens / seconds")
    for design, s in summary.items():
        print(f"{design:<19} {s['right']:>3} / {s['asks']:<3}    {s['multi_right']:>3} / {s['multi_asks']:<3}        "
              f"{s['tickets_all_right']:>2} / {len(tickets):<2}            {s['calls']:>4}   {s['tokens']:>6}   "
              f"{s['seconds']:>6.0f}    {s['single_calls']} / {s['single_tokens']} / {s['single_seconds']:.0f}")


if __name__ == "__main__":
    main()
