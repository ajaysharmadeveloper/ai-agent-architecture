# Support team topologies (lesson 23)

Six narrow specialists (orders, refunds, payments, warranty, exchanges, product care) wired three ways, run on the
same fourteen customer messages:

- `flat`: one supervisor plans for all six and writes the reply (lesson 22's pattern).
- `hierarchical`: a top supervisor hands parts to two team leads, an orders team (orders, refunds, payments) and a
  product team (warranty, exchanges, product care); each lead plans for its own three.
- `peer_to_peer`: no supervisor. A front desk hands the conversation to a specialist with a `transfer_to_...` tool,
  any specialist can hand it on, and whoever holds it when it stops writes the reply. Capped at 6 handoffs.

The scoreboard counts asks answered right, model calls, tokens, seconds, handoffs, and ping-pongs (the
conversation going straight back to the agent that just handed it over).

## Run it

```
ollama pull qwen3:8b
python evaluate.py             # fourteen tickets, three topologies
python evaluate.py --only T9   # one ticket
python -m pytest -q            # offline checks
```

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lesson 22, plus the payments, exchanges and product-care pages |
| `topologies.py` | the six specialists, the two teams, flat, hierarchical and peer to peer |
| `tickets.py` | lesson 22's twelve messages plus T9 and T10, which need both teams |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes |
| `test_topologies.py` | offline tests |

The shop is made up for the course.
