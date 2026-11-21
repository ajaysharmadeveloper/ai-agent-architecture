"""Re-apply tickets.py to the replies and actions already in evaluate.run.txt, without calling the model.

Used after a grader fix (a reply that said "a 12-month warranty" was first marked wrong). The model's words are
untouched; only the RIGHT / MISSED lines and the summary are recomputed.

    python regrade.py evaluate.run.txt
"""
import ast
import re
import sys

from tickets import TICKETS, grade

BY_ID = {t["id"]: t for t in TICKETS}


def main(path: str) -> None:
    lines = open(path).read().split("\n")
    out, summary, design, block = [], {}, None, None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("===== SUMMARY"):
            break
        m = re.match(r"===== (\w+) =====", line)
        if m:
            design = m.group(1)
            summary[design] = {"asks": 0, "right": 0, "multi_right": 0, "multi_asks": 0, "all": 0, "n": 0, "head": {}}
        m = re.match(r"\[(\w+)\] \d+/(\d+) right · (\d+) calls · (\d+) tokens · ([\d.]+) s", line)
        if m:
            block = {"id": m.group(1), "calls": int(m.group(3)), "tokens": int(m.group(4)), "seconds": float(m.group(5)),
                     "head_at": len(out)}
        if line.startswith("  actions: "):
            block["actions"] = ast.literal_eval(line[len("  actions: "):])
        if line.startswith("  reply: "):
            reply = [line[len("  reply: "):]]
            i += 1
            while not re.match(r"    (RIGHT|MISSED)  ", lines[i]):
                reply.append(lines[i])
                i += 1
            out.append(line)
            out.extend(reply[1:])
            t = BY_ID[block["id"]]
            verdicts = grade(t, "\n".join(reply), block["actions"])
            while i < len(lines) and re.match(r"    (RIGHT|MISSED)  ", lines[i]):
                i += 1
            out.extend(f"    {'RIGHT' if ok else 'MISSED'}  {name}" for name, ok in verdicts)
            right = sum(ok for _, ok in verdicts)
            out[block["head_at"]] = (f"[{t['id']}] {right}/{len(verdicts)} right · {block['calls']} calls · "
                                     f"{block['tokens']} tokens · {block['seconds']:.1f} s")
            s = summary[design]
            s["asks"] += len(verdicts); s["right"] += right; s["all"] += right == len(verdicts); s["n"] += 1
            if t["id"].startswith("T"):
                s["multi_right"] += right; s["multi_asks"] += len(verdicts)
            continue
        out.append(line)
        i += 1
    old = "\n".join(lines[i:])
    out.append(old)
    out.append("\n===== REGRADED (regrade.py, same replies, fixed grader) =====")
    out.append("design              asks right   multi-part asks   tickets all right")
    for d, s in summary.items():
        out.append(f"{d:<19} {s['right']:>3} / {s['asks']:<3}      {s['multi_right']:>3} / {s['multi_asks']:<3}        {s['all']:>2} / {s['n']}")
    open(path, "w").write("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
