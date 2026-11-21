"""Run the six tickets through the three versions on the local model and print the scoreboard.

    python evaluate.py              # all three (around 15 minutes on a laptop)
    python evaluate.py --only D     # one ticket

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import sys
import time

import local_llm
from pipeline import STAGES, run
from shop import Shop
from tickets import TICKETS, survived

MODES = ["message_passing", "shared_rewrite", "shared_append"]


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    tickets = [t for t in TICKETS if only in (None, t["id"])]
    n_details = sum(len(t["details"]) for t in tickets)
    n_own = sum(sum(survived(d, t["text"]) for d in t["details"]) for t in tickets)
    summary = {}
    for mode in MODES:
        print(f"\n===== {mode} =====")
        s = {"served": 0, "all_right": 0, "tokens": 0, "calls": 0, "seconds": 0.0,
             "reached": [0] * len(STAGES)}
        for t in tickets:
            shop = Shop()
            local_llm.reset_usage()
            start = time.time()
            out = run(t["text"], shop, mode)
            seconds = time.time() - start
            s["tokens"] += local_llm.USAGE["prompt_tokens"]
            s["calls"] += local_llm.USAGE["calls"]
            s["seconds"] += seconds
            print(f"\n[{t['id']}] {local_llm.USAGE['calls']} calls · {local_llm.USAGE['prompt_tokens']} tokens · {seconds:.1f} s")
            print(f"  customer: {t['text']}")
            for stage, given, written in zip(STAGES, out["inputs"], out["outputs"]):
                kept = [d["name"] for d in t["details"] if survived(d, given)]
                print(f"  -> {stage['name']} was given {len(kept)}/{len(t['details'])} details")
                print(f"     wrote: {written}")
            own = [d for d in t["details"] if survived(d, t["text"])]  # only details the customer actually wrote
            for i, given in enumerate(out["inputs"]):
                s["reached"][i] += sum(survived(d, given) for d in own)
            served = [(d["name"], bool(d["final"](out["reply"], shop.actions))) for d in t["details"]]
            s["served"] += sum(ok for _, ok in served)
            s["all_right"] += all(ok for _, ok in served)
            print(f"  actions: {shop.actions}")
            for name, ok in served:
                print(f"    {'SERVED' if ok else 'LOST'}  {name}")
        summary[mode] = s
    print("\n===== SUMMARY =====")
    print("details still in what each agent was given to read: " + " / ".join(st["name"] for st in STAGES))
    print("mode               details served   tickets all right   intake/investigator/resolver/writer   calls   tokens   seconds")
    for mode, s in summary.items():
        reached = " / ".join(str(r) for r in s["reached"])
        print(f"{mode:<18} {s['served']:>3} / {n_details:<3}        {s['all_right']:>2} / {len(tickets):<2}             "
              f"{reached:<20}  (of {n_own})   {s['calls']:>4}   {s['tokens']:>6}   {s['seconds']:>6.0f}")


if __name__ == "__main__":
    main()
