# Guardrails for AI agents: output validation (lesson 27)

A refund agent reads a customer's message, looks up the order, and writes one object for the shop's payment system:
`order_id`, `amount_inr`, `method` and the `customer_reply`. The payment system (`Shop.payout`) does exactly what it is
told, like most downstream code. So whatever the agent outputs either pays the right refund, pays a wrong one, or
crashes the payment system.

Four ways to treat the output before anything acts on it:

- `raw`: ask for JSON in the prompt, parse it, pay it.
- `schema`: the output is constrained to a JSON schema with Ollama's `format`, built from the Pydantic model with
  `model_json_schema()`. The shape is guaranteed; the content isn't checked.
- `validated`: the schema, plus a Pydantic model whose validator checks the content against the order: the order is
  real and in the customer's message, the amount is that order's price, the method matches how it was paid, and the
  reply gives the right timeline and says where the money goes. Anything invalid is held for a person.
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
python evaluate.py --only P3    # one request
python -m pytest -q             # offline checks with a stand-in model
```

The scoreboard counts refunds paid right, refunds fully right (the reply too), wrong payouts that went out, crashes,
refunds held for a person, refunds the repair loop fixed, repair tries, and outputs that passed every check and were
still the wrong refund.

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lessons 22 to 26, two new orders (61720 cash on delivery, 61844 net banking), and the payment system |
| `guardrails.py` | the `Payout` model and its content checks, the agent, and the four ways |
| `messages.py` | eight refund requests, each with the payout and the reply the rules say is right |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes |
| `test_guardrails.py` | offline tests |
| `requirements.txt` | `pydantic` |

The shop, its orders and its pages are made up for the course.
