"""Measure grounding, citations and freshness.

    python evaluate.py

PART 1: the four answer modes on 12 questions. RIGHT / MIXED / STALE / WRONG, and whether every citation checks out.
PART 2: the reindex. Build the index from the pages as they were BEFORE 1 November, ask, then edit the pages
        and refresh: count what was re-embedded, and ask again.
Every reply is printed. Every summary line is computed, nothing is typed in.
"""
import time

from grounded import MODES, HelpCentre, answer
from pages import CHANGES_DIR, load_pages
from questions import QUESTIONS, grade


def part1(hc):
    lines = []
    for mode in MODES:
        print(f"PART 1  {mode}")
        counts = {"RIGHT": 0, "MIXED": 0, "STALE": 0, "WRONG": 0}
        cited = valid = invalid = tokens = 0
        for n, q in enumerate(QUESTIONS, start=1):
            r = answer(hc, q["q"], mode)
            g = grade(r["answer"], q)
            counts[g] += 1
            c = r["citations"]
            cited += bool(c["cited"])
            valid += c["valid"]
            invalid += c["invalid"]
            tokens += r["prompt_tokens"]
            print(f"  Q{n:<2} {g:<5} [{q['kind']}]  read: {', '.join(r['read'])}")
            print(f"        citations: {c}")
            print(f"        answer: {' '.join(r['answer'].split())}")
        lines.append(f"  {mode:<8} right {counts['RIGHT']:>2}/12   mixed {counts['MIXED']:>2}   stale {counts['STALE']:>2}   wrong {counts['WRONG']:>2}   "
                     f"answers with a citation {cited:>2}/12   citations valid {valid}, invalid {invalid}   tokens {tokens / 12:.0f}")
        print()
    return lines


def part2():
    before = load_pages() | {p.stem: p.read_text() for p in sorted(CHANGES_DIR.glob("*-before.md"))}
    before = {name.replace("-before", ""): text for name, text in before.items()}
    started = time.time()
    hc = HelpCentre(pages=before)
    full = round(time.time() - started, 2)
    q = QUESTIONS[0]
    print(f"PART 2  index built from the pages as they were before 1 November: {len(hc.sections)} sections, {full} s")
    r = answer(hc, q["q"], "dated")
    print(f"  pages edited, index NOT refreshed:  {grade(r['answer'], q)}  read: {', '.join(r['read'])}")
    print(f"        answer: {' '.join(r['answer'].split())}")
    report = hc.load(load_pages())
    print(f"  refresh: kept {report['kept']}, embedded {report['embedded']} {report['embedded_ids']}, "
          f"removed {report['removed']}, {report['seconds']} s")
    r = answer(hc, q["q"], "dated")
    print(f"  after the refresh:                  {grade(r['answer'], q)}  read: {', '.join(r['read'])}")
    print(f"        answer: {' '.join(r['answer'].split())}")
    return [f"  reindex  full build {len(hc.sections)} sections {full} s; refresh embedded {report['embedded']} of "
            f"{report['sections']} in {report['seconds']} s"]


if __name__ == "__main__":
    hc = HelpCentre()
    print(f"indexed {len(hc.sections)} sections\n")
    lines = part1(hc)
    lines += part2()
    print("\nsummary")
    print("\n".join(lines))
