"""Run the eight refund requests through the three designs on the local model.

Each model design runs three times at Ollama's default temperature (0.8), with seeds 1, 2 and 3, because that is how a
model behaves when nobody pins it. all_model also runs once at temperature 0 (seed 7), the setting every earlier lesson
used. all_code has no model, so its three runs are the same code three times.

    python evaluate.py              # everything
    python evaluate.py --only S2    # one message

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import re
import sys
import time

import local_llm
from messages import MESSAGES
from steps import DESIGNS

RUNS = [("all_model", 0, [7]), ("all_model", 0.8, [1, 2, 3]), ("all_code", None, [1, 2, 3]),
        ("split", 0.8, [1, 2, 3])]


def answer_of(out: dict) -> tuple:
    return (out["decision"], out["order_id"], out["total"], out["method"])


def reply_right(m: dict, reply: str) -> bool:
    decision, _, total, method = m["right"]
    if decision == "decline":
        return bool(re.search(r"\b30\b|thirty", reply, re.I)) and not re.search(r"refund of ₹|will be refunded", reply, re.I)
    timeline = r"5\s*(?:to|-|–)\s*7" if method == "original_payment" else r"7\s*(?:to|-|–)\s*10"
    return bool(re.search(rf"{total:,}|\b{total}\b", reply)) and bool(re.search(timeline, reply))


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    messages = [m for m in MESSAGES if only in (None, m["id"])]
    summary = []
    for design, temperature, seeds in RUNS:
        label = f"{design} @ {temperature}" if temperature is not None else design
        print(f"\n===== {label} =====")
        s = {"label": label, "runs": 0, "right": 0, "fully_right": 0, "changed": 0, "calls": 0, "tokens": 0,
             "seconds": 0.0}
        for m in messages:
            print(f"\n[{m['id']}] right: {m['right']}")
            print(f"  customer: {m['text']}")
            answers = []
            for seed in seeds:
                if temperature is not None:
                    local_llm.SAMPLING.update(temperature=temperature, seed=seed)
                local_llm.reset_usage()
                start = time.time()
                out = DESIGNS[design](m["text"])
                s["seconds"] += time.time() - start
                s["calls"] += local_llm.USAGE["calls"]
                s["tokens"] += local_llm.USAGE["prompt_tokens"]
                s["runs"] += 1
                answer = answer_of(out)
                answers.append(answer)
                ok = answer == m["right"]
                good_reply = reply_right(m, out["reply"])
                s["right"] += ok
                s["fully_right"] += ok and good_reply
                tag = f"seed {seed}" if temperature is not None else f"run {seed}"
                print(f"  {tag}: {'RIGHT' if ok else 'WRONG'} {answer} items={out['items']} · reply "
                      f"{'RIGHT' if good_reply else 'WRONG'}: {out['reply']}")
            if len(set(answers)) > 1:
                s["changed"] += 1
                print(f"  CHANGED BETWEEN RUNS: {len(set(answers))} different answers to the same message")
        summary.append(s)
    local_llm.SAMPLING.update(temperature=0, seed=7)
    print("\n===== SUMMARY =====")
    print("design              answers right   fully right   messages whose answer changed between runs   calls   tokens   seconds")
    for s in summary:
        print(f"{s['label']:<19} {s['right']:>3} / {s['runs']:<3}       {s['fully_right']:>3} / {s['runs']:<3}     "
              f"{s['changed']:>2} / {len(messages)}                                      {s['calls']:>5}   {s['tokens']:>6}"
              f"   {s['seconds']:>6.0f}")


if __name__ == "__main__":
    main()
