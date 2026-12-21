# Timeouts, budgets and loop limits for AI agents (lesson 29)

A "where is my order" agent looks the order up, checks the courier's live tracking, and writes its answer as JSON:
the order, its status, the date it arrived or will arrive, and the reply. Code checks the answer and sends any error
back so the agent can fix it (lesson 27).

Two things in here make a run hang or go on forever, and both are the kind real systems have:

- **A slow tool.** Order 62300's courier tracking API takes 30 seconds to answer.
- **A retry that can never succeed.** The answer check expects every order to exist and to have a date. An order that hasn't shipped (61230) or doesn't
  exist (61999) has no honest date, so its answer can never pass. That's a bug in the check, and limits are what
  protect you from bugs you haven't found yet.

Three ways to stop the agent:

- `no_limits`: tools run as long as they take, and the agent retries until its answer passes. The only stop is a
  25-call safety cap, so the experiment ends; a run that reaches it is a runaway.
- `turn_cap`: at most 8 model calls, then a generic "something went wrong".
- `limits`: the 8-call cap, a 3 second timeout on every tool call, a 60 second deadline and a 20,000 token budget for
  the run, and a stuck check (the same answer twice in a row). When any limit trips, the agent gets one last call with
  no tools and no format to write the most honest reply it can, and the case goes to a person.

## Run it

Needs [Ollama](https://ollama.com) and one model, no API key:

```
ollama pull qwen3:8b
python evaluate.py              # eight messages, three ways
python evaluate.py --only W2    # one message
python probes.py                # can the model loop on its own
python -m pytest -q             # offline checks with a stand-in model
```

The scoreboard counts right replies, runaways, limits that tripped, cases handed to a person, generic errors, answers
the agent tried, and the model calls, tokens, total seconds and longest single run for each way.

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | orders, the order lookup, and the courier tracking tool (one slow courier) |
| `limits.py` | the agent, its answer check (with the bug), and the three ways to stop it |
| `messages.py` | eight "where is my order" messages and how each reply is graded |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes (`evaluate.v1.run.txt`: the first run, same answers, before tool timeouts were printed) |
| `probes.py`, `probes.run.txt` | three tries at making the model loop on its own (call again, busy retry, endless pages): all 18 runs stopped after 2 calls |
| `test_limits.py` | offline tests |

The shop, its orders and its pages are made up for the course.
