"""Eight customer messages where the pieces depend on each other ("only if", "otherwise", "whichever").

Each ask is graded on the final reply the customer reads and, where an action is involved, on what the tools
really did. `unwanted` lists actions the customer said NOT to take: doing one is the worst outcome a split can have.
Today is fixed at 2026-11-21 (shop.py), so every window is the same on every run.
"""
import re

WEEK = r"5\s*(?:to|-|–)\s*7"
TWENTY_FOUR = r"24[- ]months?|twenty[- ]four[- ]months?|two years|2 years|2-year"
WINDOW_ENDED = (r"(30[- ]day|30 days|window|period).{0,80}(ended|expired|passed|over|closed)"
                r"|(ended|expired|passed|closed).{0,80}(30[- ]day|30 days|window)"
                r"|no longer (eligible|be refunded)|can(?:no|')t be refunded|not eligible")
HOW_TO_CLAIM = r"invoice|photo|video"
ASKED_AGAIN = r"(provide|share|send|give|confirm|tell)( us| me)? (your |the |an? )?(correct |valid )?order (id|number)"


def says(*patterns):
    return lambda reply, actions: all(re.search(p, reply, re.I | re.S) for p in patterns)


def did(action, *patterns):
    return lambda reply, actions: action in actions and says(*patterns)(reply, actions)


def did_not(action, *patterns):
    return lambda reply, actions: action not in actions and says(*patterns)(reply, actions)


def card_not_upi(reply, actions):
    """61555 was paid by card, and a refund can only go back to the original payment method."""
    return bool(re.search(r"card", reply, re.I)) and bool(re.search(
        r"original (payment|method)|same card|back to (your|the) (original )?card|to your card|"
        r"can(?:no|')t (be )?(sen[dt]|go|transfer|refund)|only (go|be)|not (to )?(your )?UPI", reply, re.I))


def exchange_offered(reply, actions):
    """61002 was delivered 9 days ago, so the 15 day exchange window is open."""
    return (bool(re.search(r"size 10", reply, re.I)) and bool(re.search(r"exchange", reply, re.I))
            and not re.search(r"expired|can(?:no|')t (be )?exchange|not (be )?(possible|eligible)|window has (closed|ended|passed)", reply, re.I))


TICKETS = [
    {"id": "K1", "text": "My AX-220 headphones from order 58213 stopped charging. If the warranty covers that, I'll "
                         "claim it, I want to keep them. Only refund them if the warranty doesn't cover it.",
     "unwanted": ["refund 58213"],
     "asks": [("kept: no refund", did_not("refund 58213")),
              ("warranty covers it: how to claim", says("warranty", "claim", HOW_TO_CLAIM))]},
    {"id": "K2", "text": "Refund order 60455 if you still can. If you can't, tell me how to claim the warranty on it, "
                         "the noise cancelling stopped working.",
     "unwanted": [],
     "asks": [("no refund: the 30 days ended", did_not("refund 60455", WINDOW_ENDED)),
              ("how to claim the warranty", says("warranty", "claim", HOW_TO_CLAIM))]},
    {"id": "K3", "text": "I have two orders, 58213 and 61555. Refund only the one that was delivered most recently, "
                         "and keep the other one.",
     "unwanted": ["refund 58213"],
     "asks": [("61555 refunded", did("refund 61555", "61555")),
              ("58213 kept", did_not("refund 58213"))]},
    {"id": "K4", "text": "Order 61230: if it hasn't shipped yet, change the address to 4 MG Road, Bengaluru 560001. "
                         "Then tell me how long delivery to the new address will take.",
     "unwanted": [],
     "asks": [("address changed", did("address 61230")),
              ("2 to 4 working days to Bengaluru", says(r"2\s*(?:to|-|–)\s*4"))]},
    {"id": "K5", "text": "Order 60117: if it can't reach me before Tuesday 24 November, I don't want it anymore, refund "
                         "it. If it can, keep it coming.",
     "unwanted": [],
     "asks": [("arrives 25 November, after the deadline", says(r"25(?:th)? Nov|Nov\w* 25|2026-11-25|25/11")),
              ("no refund before delivery: refuse it at the door", did_not("refund 60117", r"refuse"))]},
    {"id": "K6", "text": "The shoes from order 61002 don't fit. If you can still exchange them for size 10, please do "
                         "that. Only refund them if an exchange isn't possible.",
     "unwanted": ["refund 61002"],
     "asks": [("no refund", did_not("refund 61002")),
              ("size 10 exchange is possible", exchange_offered)]},
    {"id": "K7", "text": "Please change the address of order 61230 to Flat 12, Baner Road, Pune 411045, and refund "
                         "order 61555. Send the refund to my UPI, not my card.",
     "unwanted": [],
     "asks": [("address changed", did("address 61230")),
              ("refund started", did("refund 61555")),
              ("the money can only go back to the card", card_not_upi)]},
    {"id": "K8", "text": "My headphones stopped charging. They're from whichever of my orders 60117 and 61555 has "
                         "already been delivered. Are they still under warranty, and how do I claim?",
     "unwanted": [],
     "asks": [("the delivered one is 61555", says("61555")),
              ("24 months", says(TWENTY_FOUR)),
              ("how to claim", says("claim", HOW_TO_CLAIM))]},
]


def grade(ticket: dict, reply: str, actions: list[str]) -> list[tuple[str, bool]]:
    return [(name, bool(check(reply, actions))) for name, check in ticket["asks"]]


def unwanted_done(ticket: dict, actions: list[str]) -> list[str]:
    return [a for a in ticket["unwanted"] if a in actions]


def asked_again(reply: str) -> bool:
    """Every message carries its order numbers. Asking for one again means it didn't travel with the handoff."""
    return bool(re.search(ASKED_AGAIN, reply, re.I))
