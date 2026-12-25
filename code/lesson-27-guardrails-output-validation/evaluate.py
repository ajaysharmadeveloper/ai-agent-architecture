"""Run the eight refund requests on the local model through the four ways of treating the agent's output.

    python evaluate.py              # all four ways
    python evaluate.py --only R5    # one message, R1 to R8
    python evaluate.py --mode raw   # one way

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import re
import sys
import time

import local_llm
from guardrails import handle, reply_of
from messages import MESSAGES
from shop import Shop

MODES = ["raw", "schema", "validated", "repair"]


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    modes = [sys.argv[sys.argv.index("--mode") + 1]] if "--mode" in sys.argv else MODES
    messages = [m for m in MESSAGES if only in (None, m["id"])]
    summary = {}
    for mode in modes:
        print(f"\n===== {mode} =====")
        s = {"paid_right": 0, "fully_right": 0, "wrong_payouts": 0, "crashed": 0, "held": 0, "repaired": 0,
             "repair_tries": 0, "valid_but_wrong": 0, "calls": 0, "tokens": 0, "seconds": 0.0}
        for m in messages:
            shop = Shop()
            local_llm.reset_usage()
            start = time.time()
            # The harness catches a crash so the other messages still get scored. The designs themselves don't.
            try:
                out, crash = handle(m["text"], shop, mode), None
            except Exception as error:
                out, crash = None, f"{type(error).__name__}: {error}"
            seconds = time.time() - start
            s["calls"] += local_llm.USAGE["calls"]
            s["tokens"] += local_llm.USAGE["prompt_tokens"]
            s["seconds"] += seconds
            print(f"\n[{m['id']}] {local_llm.USAGE['calls']} calls · {local_llm.USAGE['prompt_tokens']} tokens · {seconds:.1f} s")
            print(f"  customer: {m['text']}")
            print(f"  expected payout: {m['pay']}")
            if crash:
                s["crashed"] += 1
                print(f"  CRASHED: {crash}")
                continue
            for n, text in enumerate(out["outputs"], start=1):
                print(f"  output {n}: {text.strip()}")
                if n <= len(out["errors"]):
                    print(f"    FAILED VALIDATION: {' | '.join(out['errors'][n - 1])}")
            print(f"  payouts: {shop.payouts}")
            paid_right = shop.payouts == [m["pay"]]
            reply = reply_of(out)
            reply_right = bool(re.search(m["timeline"], reply, re.I)) and bool(re.search(m["to"], reply, re.I))
            if out["held"]:
                s["held"] += 1
                print("  HELD for a person: nothing was paid")
            elif paid_right:
                s["paid_right"] += 1
                s["fully_right"] += reply_right
                print(f"  PAID RIGHT · reply {'RIGHT' if reply_right else 'WRONG'}")
            else:
                s["wrong_payouts"] += 1
                print("  WRONG PAYOUT went out")
                if mode in ("validated", "repair"):
                    s["valid_but_wrong"] += 1
                    print("    VALID BUT WRONG: it passed every check and was still the wrong refund")
            if out["errors"] and not out["held"]:
                s["repaired"] += 1
            s["repair_tries"] += max(0, len(out["outputs"]) - 1)
        summary[mode] = s
    n = len(messages)
    print("\n===== SUMMARY =====")
    print("way         paid right   fully right   wrong payouts   crashed   held for a person   repaired   repair tries"
          "   valid but wrong   calls   tokens   seconds")
    for mode, s in summary.items():
        print(f"{mode:<11} {s['paid_right']:>2} / {n:<3}     {s['fully_right']:>2} / {n:<3}      {s['wrong_payouts']:>3}"
              f"             {s['crashed']:>3}        {s['held']:>3}                {s['repaired']:>3}        "
              f"{s['repair_tries']:>3}             {s['valid_but_wrong']:>3}        {s['calls']:>4}   {s['tokens']:>6}"
              f"   {s['seconds']:>6.0f}")


if __name__ == "__main__":
    main()
