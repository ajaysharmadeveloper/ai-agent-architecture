# Shared state vs message passing (lesson 24)

Four agents handle one customer message in a row: intake, investigator, resolver, writer. Only one thing changes
between the three versions, which is what each agent gets to read:

- `message_passing`: each agent reads only the note the agent before it wrote.
- `shared_rewrite`: one shared notes document that every agent reads and then rewrites in full.
- `shared_append`: one shared workspace. The customer's message stays in it untouched, every agent adds its own
  section below, and everyone reads everything.

Each of the six messages carries details that only matter at the end of the chain: a phone number for the courier,
"don't call me", "refund to my UPI, not my card", "reply in Hindi", "this is about 60455, not 58213". The run
prints which details were still in front of each agent, and whether the final reply and actions served them.

## Run it

```
ollama pull qwen3:8b
python evaluate.py            # six tickets, three versions
python evaluate.py --only D   # one ticket
python -m pytest -q           # offline checks with a stand-in model
```

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lessons 22 and 23 |
| `pipeline.py` | the four stages and the three ways of passing context |
| `tickets.py` | six messages and the trace + final check for every detail |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes |
| `test_pipeline.py` | offline tests |

The shop is made up for the course.
