# Deterministic vs non-deterministic agent steps (lesson 28)

A refund has five steps: find the order, work out which items the customer is returning, check the 30 day window,
add up the total (shipping comes back only with the whole order), and pick the method and the reply. Only one of those
needs language. The other four are the shop's rules, and rules can be code.

Three designs, same eight refund requests:

- `all_model`: the model does all five steps. It looks up the order with a tool and writes its whole answer in a JSON
  schema (lesson 27), so the shape is fixed and everything inside it is the model's work.
- `all_code`: code does all five. The order number comes from a regular expression, the items from keywords, the rest
  from `shop.py`'s rules. No model at all.
- `split`: code does four steps. The model does only the one that needs language: which order and which items the
  customer means. Its schema lists only the orders the customer wrote and the items on them, and it never writes a
  number.

Each model design runs three times at Ollama's default temperature (0.8, seeds 1, 2, 3), because that's how a model
behaves when nobody pins it. `all_model` also runs once at temperature 0, the setting the earlier lessons used.

## Run it

Needs [Ollama](https://ollama.com) and one model, no API key:

```
ollama pull qwen3:8b
python evaluate.py              # eight refunds, every design
python evaluate.py --only S2    # one refund
python -m pytest -q             # offline checks, no model needed
```

The scoreboard counts answers right (decision, order, total and method), answers whose reply was right too, messages
whose answer changed between runs, and the model calls, tokens and seconds each design used.

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lessons 22 to 27, and its rules as plain functions: the order number regex, the window, the total, the method, the reply |
| `steps.py` | the three designs |
| `messages.py` | eight refunds, each with its one right answer and why |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes |
| `test_steps.py` | offline tests |

The shop, its orders and its pages are made up for the course.
