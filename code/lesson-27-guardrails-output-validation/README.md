# Guardrails for AI agents: output validation (lesson 27)

A refund agent reads a customer's message, looks up the order, and writes one object for the shop's payment system:
`order_id`, `items` (each with its price), `shipping_refund_inr`, `total_inr`, `method` and the `customer_reply`. The
payment system (`Shop.payout`) does exactly what it is told, like most downstream code. So whatever the agent outputs either pays the right refund, pays a wrong one, or
crashes the payment system.

Four ways to treat the output before anything acts on it:

- `raw`: ask for JSON in the prompt, parse it, pay it.
- `schema`: the output is constrained to a JSON schema with Ollama's `format`, built from the Pydantic model with
  `model_json_schema()`. The shape is guaranteed; the content isn't checked.
- `validated`: the schema, plus a Pydantic model whose validator checks the content against the order: the order is
  real and in the customer's message, every item is on it at its real price, the shipping fee comes back only with the
  whole order, the total adds up, the method matches how it was paid, and the reply gives the total, the right timeline
  and where the money goes. Anything invalid is held for a person.
- `repair`: validated, plus a repair loop: the validation errors go back to the model, which gets 2 tries to fix them.
  Still invalid after that: held for a person.

This lesson is about correctness. A customer trying to trick the agent is a different problem (prompt injection, lesson 40 in the
course).

## Run it

Needs [Ollama](https://ollama.com), one model and Pydantic, no API key:

```
ollama pull qwen3:8b
pip install pydantic
python evaluate.py              # eight refund requests, four ways
python evaluate.py --only R5    # one request, R1 to R8
python -m pytest -q             # offline checks with a stand-in model
```

The scoreboard counts refunds paid right, refunds fully right (the reply too), wrong payouts that went out, crashes,
refunds held for a person, refunds the repair loop fixed, repair tries, and outputs that passed every check and were
still the wrong refund.

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lessons 22 to 26, three new orders (61844 net banking; 62010 and 62115 with two items each), and the payment system |
| `guardrails.py` | the `Payout` model and its content checks, the agent, and the four ways |
| `messages.py` | eight refund requests, each with the payout and the reply the rules say is right |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes |
| `evaluate.v1.run.txt` | an earlier run on eight simple one-item refunds (P1 to P8), before the requests got harder |
| `test_guardrails.py` | offline tests |
| `requirements.txt` | `pydantic` |

The shop, its orders and its pages are made up for the course.
