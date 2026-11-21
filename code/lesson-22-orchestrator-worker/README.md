# Orchestrator-worker support desk (lesson 22)

One customer message often asks for three things at once: a refund, an address change and a warranty question.
This folder answers the same twelve messages three ways and grades every part of every reply:

- `single`: one agent with every tool and every help-centre page.
- `orchestrator_vague`: a coordinator splits the message and writes a short task for each worker.
- `orchestrator_brief`: the same coordinator, but every task must stand on its own: the objective, every fact the
  worker needs, what to report back, and what not to do.

The three workers are narrow on purpose. `orders` can look up and re-address orders and reads the shipping page,
`refunds` can look up and refund orders and reads the returns page, `warranty` can look up orders and reads the
warranty page. None of them ever sees the customer's message, only the task the coordinator wrote.

## Run it

Needs [Ollama](https://ollama.com) and one model, no API key:

```
ollama pull qwen3:8b
python evaluate.py            # all twelve tickets, three designs
python evaluate.py --only T3  # one ticket
python -m pytest -q           # offline checks, no model needed
```

The tools enforce the shop's rules themselves (a refund after 30 days or an address change on a shipped order is
refused), so the grader checks two things: what the reply tells the customer, and what the tools really did.

## Files

| File | What it is |
|---|---|
| `shop.py` | the orders, the three tools, the help-centre pages; today is fixed at 2026-11-21 |
| `agents.py` | the single agent, the three workers, the coordinator's plan / delegate / write steps |
| `tickets.py` | twelve messages and the check for every part of each |
| `evaluate.py` | runs everything and prints the scoreboard |
| `evaluate.run.txt` | the real run the lesson quotes |
| `test_orchestrator.py` | offline tests |

The shop, its orders and its pages are made up for the course.
