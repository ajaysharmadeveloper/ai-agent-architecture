# Grounding, citations and freshness (lesson 21)

On 1 November 2026 the shop changed two policies: every headphone got a longer warranty, and free
shipping moved from ₹499 to ₹999. The help-centre pages were updated. An old FAQ page from 2025, still
in the index, says the old numbers, and its questions are worded almost exactly like the customers' questions,
so it wins on similarity. A similarity score has no sense of time.

This folder measures four ways to answer from that help centre, and one way to re-index it:

| Mode | What it adds |
|---|---|
| `plain` | Lesson 18's pipeline. No sources, no dates |
| `cited` | The answer must name the section it used and copy the exact words it relied on. `check_citations()` then verifies each one: was that section retrieved, and are those words really in it? |
| `dated` | Cited, and every passage shows the date its page was updated. When passages disagree, the newer page wins |
| `max_age` | Dated, and sections from pages nobody has touched in over a year are left out of the search |

And `index_store.py` re-indexes **on change**: it keeps one vector per section keyed by a hash of its words,
so after an edit only the edited sections are embedded again.

Everything runs on your laptop through [Ollama](https://ollama.com): no API key. The shop and its pages are
made up for the lesson. Every number comes from `evaluate.run.txt`.

## Setup

```bash
ollama pull embeddinggemma
ollama pull qwen3:8b
```

## The files

| File | What it does |
|---|---|
| `help_center/` | The help centre after 1 November 2026, every page with an `<!-- updated: YYYY-MM-DD -->` line, plus the old `faq.md` |
| `changes/` | The warranty and shipping pages as they were before the change |
| `pages.py` | Loads pages with their dates, cuts them into sections, fingerprints each section |
| `index_store.py` | The change-aware vector index (`refresh()`: kept / embedded / removed) |
| `grounded.py` | The four answer modes and the citation check |
| `questions.py` | 12 questions: 6 whose answer changed, 4 that didn't, 2 the help centre can't answer |
| `evaluate.py` | Part 1: the four modes. Part 2: the stale index, then the refresh |
| `test_grounded.py` | Offline checks: `python -m pytest test_grounded.py -q` |

## Earlier runs, kept

- `evaluate.v1.run.txt`: Q1 asked "Is the AX-220 covered for a year?", and "yes" is true under the new 24-month policy
  too, so it couldn't tell fresh from stale. Reworded to "How long…". The grader also counted an answer that gave
  both the old and the new number as right; it is MIXED now.
- `evaluate.v2.run.txt`: "None of the passages mention a student discount" was graded wrong (it's a correct "I don't
  know"), and a quote trimmed with "..." failed the citation check. Both fixed in the grader, with tests.
- `evaluate.run.txt`: the run the lesson uses.

## Results (`evaluate.run.txt`, qwen3:8b + embeddinggemma, 2026-11-17)

| Mode | Right of 12 | Mixed | Stale | Wrong | Citations valid / invalid | Avg tokens |
|---|---|---|---|---|---|---|
| plain | 11 | 1 | 0 | 0 | none asked | 286 |
| cited | 10 | 1 | 1 | 0 | 17 / 0 | 330 |
| dated | 12 | 0 | 0 | 0 | 16 / 0 | 404 |
| max_age (pages older than 365 days left out) | 10 | 0 | 0 | 2 | 14 / 0 | 439 |

Reindex: full build of 62 sections 0.77 s. With the pages edited and the index not refreshed, the AX-220 answer was
12 months (stale). The refresh kept 60, embedded 2 (`warranty#0`, `shipping-and-delivery#1`) in 0.04 s, and the same
question got 24 months.
