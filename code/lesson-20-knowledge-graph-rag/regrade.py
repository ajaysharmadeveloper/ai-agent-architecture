"""Re-grade a finished run file with the current questions.py, without calling the model.

    python regrade.py evaluate.run.txt

Every answer is printed in full on its own "answer:" line, so a grader fix can be applied to old runs. Prints, per
strategy and part, how many answers are right before (as the run file says) and after re-grading.
"""
import re
import sys

from questions import RELATIONSHIP, TEXT, grade, text_right


def regrade(path: str) -> list[str]:
    out, part, name, rows = [], None, None, []

    def close():
        if name:
            qs = RELATIONSHIP if part == "1" else TEXT
            before = sum(r[1] == "RIGHT" for r in rows)
            after = sum((grade(a, qs[n - 1])["right"] if part == "1" else text_right(a, qs[n - 1])) for n, _, a in rows)
            label = "relationship" if part == "1" else "text"
            out.append(f"  {label} {name:<13} right {after:>2}/{len(qs)}   (run file said {before})")

    q = None
    for line in open(path):
        m = re.match(r"PART (\d)\s+(\S+)", line)
        if m:
            close()
            part, name, rows = m.group(1), m.group(2), []
            continue
        m = re.match(r"  Q(\d+)\s+(RIGHT|WRONG)", line)
        if m:
            q = (int(m.group(1)), m.group(2))
            continue
        m = re.match(r"\s+answer: (.*)", line)
        if m and q:
            rows.append((q[0], q[1], m.group(1)))
            q = None
    close()
    return out


if __name__ == "__main__":
    for path in sys.argv[1:] or ["evaluate.run.txt"]:
        print(path)
        print("\n".join(regrade(path)))
