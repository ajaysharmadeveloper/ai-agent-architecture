# Handoffs and task decomposition (lesson 25)

A coordinator splits one customer message into pieces and hands each piece to a narrow worker (orders, refunds,
warranty, exchanges). Every message here has pieces that depend on each other: "only refund it if the warranty
doesn't cover it", "refund the one delivered most recently", "if it hasn't shipped, change the address".

Four designs, same workers, same tools, same model:

- `one_liners`: the coordinator writes one line per piece, every piece runs at the same time, and each worker
  reports back in its own words.
- `packets`: every piece travels as a handoff packet: the task, the customer's own words for it (code checks the
  quote is really in the message), the order numbers, and which piece it waits for. A waiting piece gets the earlier
  report and decides for itself whether its condition holds. Reports are free text.
- `packets_typed`: the same packets, but every worker reports in a fixed format (`outcome`, `facts`,
  `tell_customer`). Code reads the outcome and decides whether a waiting piece runs at all. For an action, the
  outcome comes from the tool, not from the model.
- `packets_checked`: `packets_typed` plus the two fixes the first run's trace pointed at. Every piece has a kind
  (check, action, answer), code checks that each condition can actually match what the piece it waits for can
  return, and hands a broken plan back to the coordinator once. A check that decides an action is answered by the
  `check_order` tool, which does the date maths in code.

In all four, the tool calls that really ran travel with every report (lesson 22's check).

## Run it

Needs [Ollama](https://ollama.com) and one model, no API key:

```
ollama pull qwen3:8b
python evaluate.py              # eight messages, four designs
python evaluate.py --only K1    # one message
python -m pytest -q             # offline checks with a stand-in model
```

The scoreboard counts asks answered right, unwanted actions (something the customer said not to do), replies that
ask for an order number the customer already gave, quotes that weren't really in the message, pieces code skipped,
plans code sent back, model calls, tokens and seconds.

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lessons 22 to 24, plus `check_order`; today is fixed at 2026-11-21 |
| `handoffs.py` | the workers, the two kinds of plan, the handoff packet, the typed result, the coordinator |
| `tickets.py` | eight messages, the check for every ask, and the actions each customer didn't want |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes (run 2) |
| `evaluate.v1.run.txt` | run 1, three designs: the trace that showed why typed results alone didn't help |
| `test_handoffs.py` | offline tests |

The shop, its orders and its pages are made up for the course.
