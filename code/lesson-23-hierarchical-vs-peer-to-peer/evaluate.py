"""Run the fourteen tickets through three topologies on the local model and print the scoreboard.

    python evaluate.py              # all three (around 40 minutes on a laptop)
    python evaluate.py --only T9    # one ticket

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import sys
import time

import local_llm
from shop import Shop
from tickets import TICKETS, grade
from topologies import flat, handoffs, hierarchical, peer_to_peer, ping_pongs

DESIGNS = {"flat": flat, "hierarchical": hierarchical, "peer_to_peer": peer_to_peer}


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    tickets = [t for t in TICKETS if only in (None, t["id"])]
    summary = {}
    for design, fn in DESIGNS.items():
        print(f"\n===== {design} =====")
        s = {"asks": 0, "right": 0, "all_right": 0, "calls": 0, "tokens": 0, "seconds": 0.0,
             "handoffs": 0, "ping_pongs": 0, "stopped": 0, "one_ask_seconds": 0.0, "one_ask_calls": 0}
        for t in tickets:
            shop = Shop()
            local_llm.reset_usage()
            start = time.time()
            out = fn(t["text"], shop)
            seconds = time.time() - start
            verdicts = grade(t, out["reply"], shop.actions)
            right = sum(ok for _, ok in verdicts)
            calls, tokens = local_llm.USAGE["calls"], local_llm.USAGE["prompt_tokens"]
            s["asks"] += len(verdicts)
            s["right"] += right
            s["all_right"] += right == len(verdicts)
            s["calls"] += calls
            s["tokens"] += tokens
            s["seconds"] += seconds
            s["handoffs"] += handoffs(out["trace"]) if design == "peer_to_peer" else 0
            s["ping_pongs"] += ping_pongs(out["trace"])
            s["stopped"] += out["reply"].startswith("(stopped")
            if t["id"].startswith("S"):
                s["one_ask_seconds"] += seconds
                s["one_ask_calls"] += calls
            print(f"\n[{t['id']}] {right}/{len(verdicts)} right · {calls} calls · {tokens} tokens · {seconds:.1f} s")
            print(f"  customer: {t['text']}")
            for step in out["trace"]:
                print(f"  {step}")
            print(f"  actions: {shop.actions}")
            print(f"  reply: {out['reply']}")
            for name, ok in verdicts:
                print(f"    {'RIGHT' if ok else 'MISSED'}  {name}")
        summary[design] = s
    print("\n===== SUMMARY =====")
    print("design         asks right   tickets all right   calls   tokens   seconds   handoffs   ping-pongs   stopped   one-ask: calls / seconds")
    for design, s in summary.items():
        print(f"{design:<14} {s['right']:>3} / {s['asks']:<3}     {s['all_right']:>2} / {len(tickets):<2}             "
              f"{s['calls']:>4}   {s['tokens']:>6}   {s['seconds']:>6.0f}   {s['handoffs']:>6}     {s['ping_pongs']:>6}     "
              f"{s['stopped']:>4}      {s['one_ask_calls']} / {s['one_ask_seconds']:.0f}")


if __name__ == "__main__":
    main()
