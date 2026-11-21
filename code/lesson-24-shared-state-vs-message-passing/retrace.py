"""Recount, from the notes already in evaluate.run.txt, which of the CUSTOMER'S OWN details were in front of each agent.

The first count in evaluate.py also checked one detail the customer never wrote (F's "warranty claim" is an outcome,
not something the message says), so every column started at 17, not 18. This keeps only the details whose words are in
the customer's message, rebuilds what each agent was given from the logged notes, and recounts. No model call; the
served / lost results are untouched.

    python retrace.py evaluate.run.txt
"""
import re
import sys

from pipeline import STAGES
from tickets import TICKETS, survived

BY_ID = {t["id"]: t for t in TICKETS}
NAMES = [s["name"] for s in STAGES]


def parse(path: str) -> dict:
    lines = open(path).read().split("\n")
    runs, mode, tid, stage = {}, None, None, None
    for line in lines:
        if line.startswith("===== SUMMARY"):
            break
        m = re.match(r"===== (\w+) =====", line)
        if m:
            mode = m.group(1)
            runs[mode] = {}
            continue
        m = re.match(r"\[(\w+)\] \d+ calls", line)
        if m:
            tid = m.group(1)
            runs[mode][tid] = {}
            continue
        m = re.match(r"  -> (\w+) was given", line)
        if m:
            stage = m.group(1)
            continue
        if line.startswith("  actions:") or line.startswith("    SERVED") or line.startswith("    LOST"):
            stage = None
            continue
        if stage and line.startswith("     wrote: "):
            runs[mode][tid][stage] = line[len("     wrote: "):]
        elif stage:
            runs[mode][tid][stage] += "\n" + line
    return runs


def main(path: str) -> None:
    runs = parse(path)
    out = ["", "", "===== RETRACED (retrace.py: only the customer's own details, rebuilt from the logged notes) ====="]
    total = sum(sum(survived(d, t["text"]) for d in t["details"]) for t in TICKETS)
    out.append(f"customer details in the {len(TICKETS)} messages: {total}")
    out.append("mode               given to: " + " / ".join(NAMES))
    for mode, tickets in runs.items():
        reach = [0] * len(NAMES)
        for tid, notes in tickets.items():
            t = BY_ID[tid]
            own = [d for d in t["details"] if survived(d, t["text"])]
            written = [notes[n] for n in NAMES]
            for i in range(len(NAMES)):
                if mode == "shared_append":
                    given = "\n\n".join([t["text"], *written[:i]])
                else:
                    given = t["text"] if i == 0 else written[i - 1]
                reach[i] += sum(survived(d, given) for d in own)
        out.append(f"{mode:<18} {' / '.join(str(r) for r in reach)}   (of {total})")
    with open(path, "a") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
