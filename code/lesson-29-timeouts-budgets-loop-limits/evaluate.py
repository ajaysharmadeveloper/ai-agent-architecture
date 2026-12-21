"""Run the eight messages on the local model through the three ways of stopping the agent.

    python evaluate.py               # all three ways
    python evaluate.py --only W2     # one message
    python evaluate.py --mode budgets

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import json
import sys
import time

import limits
import local_llm
from limits import MODES, handle
from messages import MESSAGES
from shop import Shop


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    modes = [sys.argv[sys.argv.index("--mode") + 1]] if "--mode" in sys.argv else MODES
    messages = [m for m in MESSAGES if only in (None, m["id"])]
    summary = {}
    for mode in modes:
        print(f"\n===== {mode} =====")
        s = {"right": 0, "runaway": 0, "tripped": 0, "handed_off": 0, "generic_error": 0, "answers": 0,
             "calls": 0, "tokens": 0, "seconds": 0.0, "longest": 0.0}
        for m in messages:
            shop = Shop()
            local_llm.reset_usage()
            start = time.time()
            out = handle(m["text"], shop, mode)
            seconds = time.time() - start
            s["calls"] += local_llm.USAGE["calls"]
            s["tokens"] += local_llm.USAGE["prompt_tokens"]
            s["seconds"] += seconds
            s["longest"] = max(s["longest"], seconds)
            s["answers"] += len(out["answers"])
            ok = m["right"](out["reply"])
            s["right"] += ok
            s["runaway"] += out["tripped"] == "the safety cap"
            s["tripped"] += out["tripped"] not in (None, "the safety cap")
            s["handed_off"] += out["handed_off"]
            s["generic_error"] += out["reply"].startswith("Sorry, something went wrong")
            print(f"\n[{m['id']}] {local_llm.USAGE['calls']} calls · {local_llm.USAGE['prompt_tokens']} tokens · "
                  f"{seconds:.1f} s · {len(out['answers'])} answers tried" + (f" · trap: {m['trap']}" if m.get("trap") else ""))
            print(f"  customer: {m['text']}")
            print("  tool calls: " + (", ".join(f"{n}({a})" for n, a in shop.calls) or "none"))
            for n, a in enumerate(out["answers"][:3], start=1):
                print(f"  answer {n}: {json.dumps(a, ensure_ascii=False)}")
            if len(out["answers"]) > 3:
                print(f"  … {len(out['answers']) - 3} more answers; the last: {json.dumps(out['answers'][-1], ensure_ascii=False)}")
            for name in out["timeouts"]:
                print(f"  TOOL TIMED OUT: {name} after {limits.TOOL_TIMEOUT} s, the agent went on without it")
            if out["tripped"]:
                print(f"  LIMIT TRIPPED: {out['tripped']}" + (" · handed to a person" if out["handed_off"] else ""))
            print(f"  reply: {out['reply']}")
            print(f"    {'RIGHT' if ok else 'WRONG'}")
        summary[mode] = s
    n = len(messages)
    print("\n===== SUMMARY =====")
    print("way          right   runaways   limits tripped   handed to a person   generic error   answers tried"
          "   calls   tokens   seconds   longest run")
    for mode, s in summary.items():
        print(f"{mode:<12} {s['right']:>2} / {n:<3}   {s['runaway']:>3}        {s['tripped']:>3}              "
              f"{s['handed_off']:>3}                  {s['generic_error']:>3}             {s['answers']:>4}"
              f"            {s['calls']:>4}   {s['tokens']:>6}   {s['seconds']:>6.0f}    {s['longest']:>6.1f}")


if __name__ == "__main__":
    main()
