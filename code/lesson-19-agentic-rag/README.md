# Agentic RAG: query planning and multi-hop search (lesson 19)

Lesson 18 built a RAG pipeline that searches once, with the customer's own words. This folder asks what
happens when one search isn't enough: questions whose answer sits in two places, where the first search
has to find out *which* product, code or rule the customer means before a second search can find the answer.

> "How long is the warranty on the headphone that comes with a hard carry case?"
>
> The product page says the hard carry case comes with the **AX-220 Pro**. The warranty page says the
> AX-220 Pro is covered for **18 months**. Neither page says both.

Everything runs on your laptop through [Ollama](https://ollama.com): no API key, nothing leaves your machine.
The shop, its help centre and the questions are made up for the lesson. Every number in the lesson comes from
`evaluate.run.txt`, the real run.

## Setup

```bash
ollama pull embeddinggemma   # turns text into a vector
ollama pull qwen3:8b         # plans the searches and writes the answer
```

Standard library only. Python 3.10 or newer.

## The files

| File | What it does |
|---|---|
| `help_center/` | Lesson 18's help centre, unchanged: 10 pages, 57 sections |
| `chunking.py`, `search.py`, `local_llm.py` | Lesson 18's chunker, meaning + keyword search and the Ollama client (plus `chat_messages` for tool calls) |
| `agentic.py` | Six ways to answer, from one search to an agent loop (below) |
| `questions.py` | 14 multi-hop questions (each needs facts from two or three sections) and lesson 18's 22 single-hop ones |
| `evaluate.py` | Runs every strategy on every question and prints each reply, then the summary |
| `recount.py` | Re-counts a finished run file, including "right AND found", without calling the model |
| `test_agentic.py` | Offline checks, no model needed: `python -m pytest test_agentic.py -q` |

## The six strategies in `agentic.py`

| Name | What happens | Model calls |
|---|---|---|
| `one_search` | Lesson 18: search once with the customer's words, top 3 sections, answer | 1 |
| `fetch_more` | The same single search, top 6 sections | 1 |
| `rewrite` | The model rewrites the question into one search query first | 2 |
| `plan` | **Query planning**: the model splits the question into up to 3 lookups, one search each, then answers | 2 |
| `agent` | **Agent loop**: the model gets a `search_help_centre` tool and decides what to search, how often, and when to stop (max 4 searches) | 2+ |
| `agent_check` | The agent loop, plus one forced check before it may answer: which search result states each fact? | 3+ |

Try one question:

```bash
python agentic.py "How long is the warranty on the headphone that comes with a hard carry case?"
```

Run everything (about 15 minutes on a laptop):

```bash
python evaluate.py > evaluate.run.txt
python recount.py evaluate.run.txt
```

## How to read the results

- **right**: the reply states the fact (`questions.py`, `says` and `says_all`).
- **found**: the sections the strategy read contain every fact the answer needs.
- **right AND found**: both. A right answer whose facts were never read is a lucky guess, and a lucky
  guess today is a confident wrong answer tomorrow. This is the honest score.

Every reply is printed in the run file, so you can judge any of them yourself.

See `evaluate.run.txt` for the numbers and the lesson for what they mean.
