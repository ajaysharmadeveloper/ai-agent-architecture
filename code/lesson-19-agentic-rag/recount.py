"""Re-count a finished run file without calling the model again.

    python recount.py evaluate.run.txt

Reads every per-question line (RIGHT/WRONG, found=yes/no, searches, calls, tokens, seconds) and prints, per
strategy: right, found, and right AND found. A right answer whose facts were never read is a lucky guess,
so "right AND found" is the honest score.
"""
import re
import sys

LINE = re.compile(r"  Q(\d+)\s+(RIGHT|WRONG)\s+found=(yes|no)\s+searches=(\d+) calls=(\d+) tokens=(\d+) ([\d.]+)s")


def recount(path: str) -> list[str]:
    part, rows, out = None, [], []

    def close():
        if part and rows:
            n = len(rows)
            right = sum(r[1] == "RIGHT" for r in rows)
            found = sum(r[2] == "yes" for r in rows)
            earned = sum(r[1] == "RIGHT" and r[2] == "yes" for r in rows)
            out.append(f"  {part:<34} right {right:>2}/{n}   found {found:>2}/{n}   right AND found {earned:>2}/{n}   "
                       f"searches {sum(int(r[3]) for r in rows) / n:.1f}   tokens {sum(int(r[5]) for r in rows) / n:>5.0f}   "
                       f"seconds {sum(float(r[6]) for r in rows) / n:.1f}")

    for line in open(path):
        m = re.match(r"PART (\d)\s+(\S+)", line)
        if m:
            close()
            part, rows = f"{'multi-hop ' if m.group(1) == '1' else 'single-hop'} {m.group(2)}", []
            continue
        m = LINE.match(line)
        if m:
            rows.append(m.groups())
    close()
    return out


if __name__ == "__main__":
    print("\n".join(recount(sys.argv[1] if len(sys.argv) > 1 else "evaluate.run.txt")))
