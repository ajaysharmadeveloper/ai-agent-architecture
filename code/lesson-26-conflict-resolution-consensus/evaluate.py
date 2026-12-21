"""Run the eight messages on the local model: three specialists propose, then five ways settle the disagreement.

    python evaluate.py               # all five ways
    python evaluate.py --only D2     # one message
    python evaluate.py --way judge   # one way

Every number in the lesson comes from this file's output (evaluate.run.txt).
"""
import json
import sys
import time

import local_llm
from disputes import MAX_ROUNDS, SETTLE, first_round
from messages import MESSAGES
from shop import Shop


def usage() -> tuple[int, int]:
    return local_llm.USAGE["calls"], local_llm.USAGE["prompt_tokens"]


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    ways = [sys.argv[sys.argv.index("--way") + 1]] if "--way" in sys.argv else list(SETTLE)
    messages = [m for m in MESSAGES if only in (None, m["id"])]
    first = {"calls": 0, "tokens": 0, "seconds": 0.0, "agreed": 0}
    s = {w: {"right": 0, "team_lead": 0, "needless_team_lead": 0, "missed_team_lead": 0, "calls": 0, "tokens": 0,
             "seconds": 0.0, "rounds": 0, "no_agreement": 0, "talked_out": 0, "changes": 0, "judged": 0} for w in ways}
    for m in messages:
        print(f"\n===== [{m['id']}] right answer: {m['right']} ({m['why']})")
        print(f"customer: {m['text']}")
        shop = Shop()
        local_llm.reset_usage()
        start = time.time()
        proposals = first_round(m["text"], shop)
        seconds = time.time() - start
        calls, tokens = usage()
        first["calls"] += calls
        first["tokens"] += tokens
        first["seconds"] += seconds
        agree = len({p["decision"] for p in proposals}) == 1
        first["agreed"] += agree
        print(f"first round: {calls} calls · {tokens} tokens · {seconds:.1f} s · {'ALL AGREE' if agree else 'DISAGREE'}")
        for p in proposals:
            mark = "right" if p["decision"] == m["right"] else "wrong"
            print(f"  {p['name']:<9} -> {p['decision']} ({mark}): {p['reason']}")
            for c in p["log"]:
                print(f"     tool {c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) -> "
                      f"{json.dumps(c['result'], ensure_ascii=False)}")
        for way in ways:
            local_llm.reset_usage()
            start = time.time()
            out = SETTLE[way](m["text"], proposals, shop)
            seconds = time.time() - start
            calls, tokens = usage()
            r = s[way]
            r["calls"] += calls
            r["tokens"] += tokens
            r["seconds"] += seconds
            ok = out["decision"] == m["right"]
            r["right"] += ok
            r["team_lead"] += out["decision"] == "team_lead"
            r["needless_team_lead"] += out["decision"] == "team_lead" and m["right"] != "team_lead"
            r["missed_team_lead"] += m["right"] == "team_lead" and out["decision"] != "team_lead"
            print(f"  [{way}] {'RIGHT' if ok else 'WRONG'} -> {out['decision']} · {calls} calls · {tokens} tokens · "
                  f"{seconds:.1f} s: {out['reason']}")
            for c in out.get("log", []):
                print(f"     tool {c['tool']}({json.dumps(c['args'], ensure_ascii=False)}) -> "
                      f"{json.dumps(c['result'], ensure_ascii=False)}")
            if way == "ladder":
                r["judged"] += out["judged"]
            if way == "debate":
                rounds = out["rounds"]
                r["rounds"] += len(rounds) - 1
                r["no_agreement"] += not out["agreed"]
                for n, rnd in enumerate(rounds[1:], start=1):
                    print(f"     round {n}: " + " · ".join(f"{p['name']} {p['decision']}" for p in rnd))
                for before, after in zip(rounds, rounds[1:]):
                    for b, a in zip(before, after):
                        if b["decision"] != a["decision"]:
                            r["changes"] += 1
                            print(f"     CHANGED SIDES: {a['name']} {b['decision']} -> {a['decision']}: {a['reason']}")
                first_by_name = {p["name"]: p["decision"] for p in rounds[0]}
                for p in rounds[-1]:
                    if first_by_name[p["name"]] == m["right"] and p["decision"] != m["right"]:
                        r["talked_out"] += 1
                        print(f"     TALKED OUT OF THE RIGHT ANSWER: {p['name']} went from {m['right']} to "
                              f"{p['decision']}: {p['reason']}")
                if not out["agreed"]:
                    print(f"     NO AGREEMENT after {MAX_ROUNDS} rounds: stopped by the round limit")
    n = len(messages)
    print("\n===== SUMMARY =====")
    print(f"first round (shared by every way): specialists all agreed on {first['agreed']} of {n} messages · "
          f"{first['calls']} calls · {first['tokens']} tokens · {first['seconds']:.0f} s")
    print("way           right   team lead   needless team lead   missed team lead   debate rounds   no agreement   "
          "talked out of right   changed sides   judged   extra calls   extra tokens   extra seconds")
    for way, r in s.items():
        print(f"{way:<12} {r['right']:>2} / {n:<3}   {r['team_lead']:>3}          {r['needless_team_lead']:>3}"
              f"                  {r['missed_team_lead']:>3}              {r['rounds']:>3}             "
              f"{r['no_agreement']:>3}            {r['talked_out']:>3}                  {r['changes']:>3}           "
              f"{r['judged']:>3}      {r['calls']:>4}        "
              f"{r['tokens']:>7}        {r['seconds']:>6.0f}")


if __name__ == "__main__":
    main()
