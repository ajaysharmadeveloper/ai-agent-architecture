# Knowledge graph RAG: the questions vectors can't answer (lesson 20)

Lesson 18's pipeline finds the few paragraphs closest to a question. Some questions have no "closest
paragraph", because the answer is a list spread over many sections, or a chain of relationships:

> "If Volta Cells stopped shipping tomorrow, which of our products could we no longer build?"
>
> The suppliers page says Volta Cells makes the LC-500 and LC-120 battery cells. Four different product
> sections say which products use those cells. The answer is the join of the two, and no single paragraph holds it.

A **knowledge graph** stores those relationships as edges (`AX-220 USES LC-500`, `Volta Cells MAKES LC-500`),
so "every product that uses X" is a complete, exact lookup instead of the top 3 search results.

Everything runs on your laptop through [Ollama](https://ollama.com): no API key. The shop, its parts wiki
and the questions are made up for the lesson. Every number comes from the real run files.

## Setup

```bash
ollama pull embeddinggemma
ollama pull qwen3:8b
```

Standard library only. Python 3.10 or newer.

## The files

| File | What it does |
|---|---|
| `help_center/` | Lesson 18's customer help centre |
| `ops_wiki/` | The internal parts wiki: products and their parts, suppliers, quality notices |
| `graph.py` | **Indexing**: the model reads each wiki section and writes edges (USES, MAKES, IS_A). Scores the graph against a hand-written truth and runs a graph check |
| `kg_agent.py` | Seven ways to answer: `rag`, `rag_top10`, `graph` (the model walks the graph one lookup at a time), `hybrid` (walking + text search), `graph_query` (the model picks ONE named query, the code walks the hops), `hybrid_query` (named queries + text search tool), `both` (top 3 passages always in the prompt + named queries) |
| `questions.py` | 12 relationship questions (expected answers computed from the truth graph) + 6 text questions |
| `evaluate.py` | Runs every strategy on every question, prints every reply and the summary |
| `regrade.py` | Re-grades a saved run file with the current grader (no model calls). The negative question's grader was fixed after the runs; `regrade.run.txt` holds the corrected counts the lesson uses |
| `test_graph.py` | Offline checks, no model: `python -m pytest test_graph.py -q` |

## Run it

```bash
python graph.py      # build graph.json from the wiki and score it (one model call per section)
python evaluate.py   # about 15 minutes on a laptop
```

## The extraction runs, all kept on purpose

The graph is only as good as the extraction, and a small model's extraction fails quietly.

| Run | Files | What changed | What happened |
|---|---|---|---|
| v1 | `graph.v1.run.txt`, `graph.v1.json`, `evaluate.v1.run.txt` | USES and MAKES only | The AX-220 Pro section says it "starts from the AX-220 build", and the model wrote those edges onto the AX-220. The whole product vanished, and the graph agent answered 1 of 12 relationship questions exactly right (re-graded, `regrade.py`). It also couldn't tell which part is the battery |
| v2 | `graph.v2.run.txt`, `graph.v2.json` | + a prompt rule (edges start at the heading's product), + `IS_A` part kinds, + `check()` | Still dropped the AX-220 Pro, and gave kinds for only 6 of 14 parts. But `check()` caught the missing product before a single question was asked |
| v3a | `graph.v3a.run.txt`, `graph.v3a.json` | + the section's subject passed explicitly, + one repair call per failing section | The AX-220 Pro came back. The AX-200 section broke on its repair (the model wrote AX-220), and the check raised a false alarm on the BX-100 ("it has no UC-2" is not an edge) |
| v3 | `graph.run.txt`, `graph.json`, `evaluate.run.txt` | + negations ignored by the check, + up to 2 repair calls, keep the best attempt | 43 of 45 true edges, 1 wrong. The AX-200 still fails after two repairs: the check flags it |
| reviewed | `review.json`, `evaluate.reviewed.run.txt` | A person fixes only the section the check flagged: 2 edges added, 1 removed, every change in the file | 45 of 45, check clean. The graph strategies run again on this graph |

Run it yourself and you may get a different graph. That's why `check()` exists: it can't make the model right, but it
tells you exactly which section to send to a person. Never answer from a graph you haven't checked.

## Results (re-graded, `regrade.run.txt`, qwen3:8b + embeddinggemma, 2026-11-17)

| Strategy | Graph | Relationship (12) | Text (6) |
|---|---|---|---|
| rag (top 3) | none | 3 | 6 |
| rag_top10 | none | 6 | 6 |
| graph (walking) | v1 | 1 | 0 |
| graph (walking) | v3, automatic | 5 | 0 |
| graph (walking) | reviewed | 7 | 0 |
| hybrid (walking + text tool) | reviewed | 6 | 3 |
| graph_query (named) | v3, automatic | 8 | 0 |
| graph_query (named) | reviewed | 11 | 0 |
| hybrid_query (named + text tool) | reviewed | 11 | 3 |
| both (top 3 passages always + named) | v3, automatic | 9 | 6 |
| both (top 3 passages always + named) | reviewed | 10 | 6 |
