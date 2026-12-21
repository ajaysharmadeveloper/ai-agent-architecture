"""Run the eight tickets through the three handoff designs on the local model and print the scoreboard.

    python evaluate.py              # all three designs
    python evaluate.py --only K1    # one ticket

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import json
import sys
import time

import local_llm
from handoffs import handle
from shop import Shop
from tickets import TICKETS, asked_again, grade, unwanted_done

MODES = ["one_liners", "packets", "packets_typed", "packets_checked"]


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    modes = [sys.argv[sys.argv.index("--mode") + 1]] if "--mode" in sys.argv else MODES
    tickets = [t for t in TICKETS if only in (None, t["id"])]
    n_asks = sum(len(t["asks"]) for t in tickets)
    summary = {}
    for mode in modes:
        print(f"\n===== {mode} =====")
        s = {"served": 0, "all_right": 0, "unwanted": 0, "pieces": 0, "quotes": 0, "real_quotes": 0,
             "waits": 0, "skipped": 0, "asked_again": 0, "plans_sent_back": 0, "calls": 0, "tokens": 0, "seconds": 0.0}
        for t in tickets:
            shop = Shop()
            local_llm.reset_usage()
            start = time.time()
            out = handle(t["text"], shop, mode)
            seconds = time.time() - start
            s["calls"] += local_llm.USAGE["calls"]
            s["tokens"] += local_llm.USAGE["prompt_tokens"]
            s["seconds"] += seconds
            print(f"\n[{t['id']}] {local_llm.USAGE['calls']} calls · {local_llm.USAGE['prompt_tokens']} tokens · {seconds:.1f} s")
            print(f"  customer: {t['text']}")
            if out["contract_errors"]:
                s["plans_sent_back"] += 1
                print("  PLAN SENT BACK by code: " + " | ".join(out["contract_errors"]))
            for p in out["pieces"]:
                s["pieces"] += 1
                wait = f" · waits for {p['waits_for']}, runs if {p['run_if']}" if p["waits_for"] else ""
                s["waits"] += bool(p["waits_for"])
                kind = f" [{p['kind']}]" if "kind" in p else ""
                print(f"  piece {p['number']} -> {p['worker']}{kind}: {p['task']}{wait}")
                if mode != "one_liners":
                    s["quotes"] += 1
                    s["real_quotes"] += p["quote_is_real"]
                    print(f"     quote ({'real' if p['quote_is_real'] else 'NOT IN THE MESSAGE'}): {p['quote']}")
                if p.get("skipped"):
                    s["skipped"] += 1
                    print(f"     SKIPPED by code: {p['skipped']}")
                    continue
                for c in p["log"]:
                    print(f"     tool {c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) -> "
                          f"{json.dumps(c['result'], ensure_ascii=False)}")
                print(f"     report: {p['report']}")
            print(f"  reply: {out['reply']}")
            print(f"  actions: {shop.actions}")
            graded = grade(t, out["reply"], shop.actions)
            bad = unwanted_done(t, shop.actions)
            s["served"] += sum(ok for _, ok in graded)
            s["all_right"] += all(ok for _, ok in graded) and not bad
            s["unwanted"] += len(bad)
            for name, ok in graded:
                print(f"    {'RIGHT' if ok else 'WRONG'}  {name}")
            if asked_again(out["reply"]):
                s["asked_again"] += 1
                print("    ASKED AGAIN  the reply asks for an order number the customer already gave")
            for action in bad:
                print(f"    UNWANTED ACTION  {action} (the customer said not to)")
        summary[mode] = s
    print("\n===== SUMMARY =====")
    print("design          asks right   tickets all right   unwanted actions   asked again   pieces   waiting pieces   "
          "skipped by code   real quotes   plans sent back   calls   tokens   seconds")
    for mode, s in summary.items():
        quotes = f"{s['real_quotes']} / {s['quotes']}" if s["quotes"] else "-"
        print(f"{mode:<15} {s['served']:>3} / {n_asks:<3}    {s['all_right']:>2} / {len(tickets):<2}             "
              f"{s['unwanted']:>2}                 {s['asked_again']:>2}            {s['pieces']:>3}      {s['waits']:>3}              {s['skipped']:>3}"
              f"               {quotes:<9}     {s['plans_sent_back']:>2}                {s['calls']:>4}   {s['tokens']:>6}   {s['seconds']:>6.0f}")


if __name__ == "__main__":
    main()
