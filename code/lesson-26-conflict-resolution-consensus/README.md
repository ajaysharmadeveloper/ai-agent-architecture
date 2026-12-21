# Conflict resolution and consensus between agents (lesson 26)

Three specialists, refunds, warranty and exchanges, each read the same customer message, look up the order and
propose what the shop should do: `refund`, `warranty_claim`, `exchange`, `team_lead` (a person has to decide) or
`decline`. Each one only knows its own help page, so they often disagree. The facts aren't the argument: every
window comes from `check_order`, which does the date maths in code (lesson 25).

Five ways to settle the disagreement, all starting from the same three first proposals:

- `coordinator`: the coordinator reads the three proposals and picks one. What most people build first.
- `vote`: majority wins. If all three disagree, there's no majority, and the tie goes to a team lead, never to
  whoever answered first.
- `debate`: each specialist reads the others' proposals and reasons, then keeps or changes its own. Rounds repeat
  until all three agree, at most 6 times. No agreement by then goes to a team lead.
- `judge`: a separate agent decides. It gets all three pages, the same tools, the proposals and the tool calls behind
  them, and is told to decide from the pages and the order facts, not from how many agree. When a page says a
  person must decide, it sends the case to a team lead.
- `ladder`: the cheap step first. If all three agree, that's the decision and nothing else runs. Only a real
  disagreement goes to the judge, and the judge can still send it to a team lead.

## Run it

Needs [Ollama](https://ollama.com) and one model, no API key:

```
ollama pull qwen3:8b
python evaluate.py               # eight messages, five ways
python evaluate.py --only D2     # one message
python evaluate.py --way judge   # one way
python -m pytest -q              # offline checks with a stand-in model
```

The scoreboard counts right decisions, cases sent to a team lead (and how many didn't need one), the one case that
needed a person but didn't get one, debate rounds, debates the round limit had to stop, specialists talked out of a
right answer, and the extra model calls, tokens and seconds each way costs on top of the shared first round.

## Files

| File | What it is |
|---|---|
| `shop.py`, `help_center/` | the same shop as lessons 22 to 25; today is fixed at 2026-11-21. The returns page adds two rules: a faulty item inside 30 days can be refunded or claimed under warranty, the customer's choice; a refund after 30 days is a goodwill exception only a team lead can approve |
| `disputes.py` | the specialists and the five ways to settle a disagreement |
| `messages.py` | eight messages, each with the one decision the pages say is right, and why |
| `evaluate.py`, `evaluate.run.txt` | the runner and the real run the lesson quotes |
| `test_disputes.py` | offline tests |

The shop, its orders and its pages are made up for the course.
