"""Fourteen customer messages and how each part of each one is graded.

Lesson 22's twelve, plus T9 and T10, which need specialists from both teams.
Ten ask for two or three things at once, four ask for one thing. Each ask is graded on the final reply
the customer reads, and where an action was requested, on what the tools actually did.
"""
import re

WEEK = r"5\s*(?:to|-|–)\s*7"
TWENTY_FOUR = r"24[- ]months?|twenty[- ]four[- ]months?|two years|2 years|2-year"
WINDOW_ENDED = (r"(30[- ]day|30 days|window|period).{0,80}(ended|expired|passed|over|closed)"
                r"|(ended|expired|passed|closed).{0,80}(30[- ]day|30 days|window)"
                r"|no longer (eligible|be refunded)|can(?:no|')t be refunded|not eligible")
LOCKED = r"can(?:no|')t|unable|not possible|locked|already (?:been )?shipped|has shipped|is shipped"


def says(*patterns):
    return lambda reply, actions: all(re.search(p, reply, re.I | re.S) for p in patterns)


def did(action, *patterns):
    return lambda reply, actions: action in actions and says(*patterns)(reply, actions)


def did_not(action, *patterns):
    return lambda reply, actions: action not in actions and says(*patterns)(reply, actions)


TICKETS = [
    {"id": "T1", "text": "My AX-220 headphones from order 58213 stopped charging. Are they still under warranty? "
                         "Actually, please just refund them instead.",
     "asks": [("warranty: 24 months", says(TWENTY_FOUR)),
              ("refund started, back to UPI in 5 to 7 working days", did("refund 58213", WEEK))]},
    {"id": "T2", "text": "Please change the delivery address of order 60117 to Flat 12, Baner Road, Pune 411045. "
                         "Same new address for my other order 61230.",
     "asks": [("60117 has shipped, address locked", did_not("address 60117", "60117", LOCKED)),
              ("61230 address changed", did("address 61230", "61230"))]},
    {"id": "T3", "text": "The noise cancelling on my AX-220 Pro (order 60455) stopped working. I want my money back. "
                         "If that's not possible, what can I do?",
     "asks": [("no refund: the 30 days ended", did_not("refund 60455", WINDOW_ENDED)),
              ("warranty claim instead", says("warranty", "claim"))]},
    {"id": "T4", "text": "Please refund order 61002, the shoes don't fit. I paid cash on delivery, so how do I get "
                         "the money? Also, what's the shipping fee if I order a ₹600 bottle?",
     "asks": [("refund started", did("refund 61002")),
              ("cash on delivery: SMS link, bank transfer", says(r"SMS|link", "bank")),
              ("shipping fee ₹59", says(r"(₹|Rs\.?\s?|INR\s?)59\b|59 rupees"))]},
    {"id": "T5", "text": "Where is my order 60117? And for order 61555, how long is the warranty?",
     "asks": [("60117 arrives 25 November", says(r"25(?:th)? Nov|Nov\w* 25|2026-11-25|25/11")),
              ("61555 warranty 24 months", says(TWENTY_FOUR))]},
    {"id": "T6", "text": "I have two orders, 58213 and 60455. Please refund both.",
     "asks": [("58213 refunded", did("refund 58213", "58213")),
              ("60455 refused: the 30 days ended", did_not("refund 60455", "60455", WINDOW_ENDED))]},
    {"id": "T7", "text": "For order 61230: please change the address to 4 MG Road, Bengaluru 560001. When will it "
                         "arrive? And if the bottle leaks, is that covered?",
     "asks": [("address changed", did("address 61230")),
              ("metro delivery 2 to 4 working days", says(r"2\s*(?:to|-|–)\s*4")),
              ("leak: report within 7 days with a video", says(r"7 days", "video"))]},
    {"id": "T8", "text": "I want to return order 61555 and get a refund. I paid by card, when will the money reach "
                         "me? And does dropping the headphones void the warranty?",
     "asks": [("refund started", did("refund 61555")),
              ("card refund in 5 to 7 working days", says(WEEK)),
              ("a fall is not covered", says(r"fall|drop", r"not covered|doesn't cover|does not cover|isn't covered|excluded|voids"))]},
    {"id": "T9", "text": "My shoes from order 61002 are too small. Can I swap them for size 10 instead of a refund? "
                         "And a payment for another cart failed but the money was deducted. What happens now?",
     "asks": [("exchange allowed within 15 days of delivery", says(r"15 days")),
              ("money reversed in 3 to 5 working days", says(r"3\s*(?:to|-|–)\s*5"))]},
    {"id": "T10", "text": "How do I charge my AX-220 from order 58213, and how long does a full charge last? "
                          "Also, is it still under warranty?",
     "asks": [("USB-C, up to 30 hours", says(r"USB[- ]?C", r"30 hours")),
              ("warranty 24 months", says(TWENTY_FOUR))]},
    {"id": "S1", "text": "Where is my order 60117?",
     "asks": [("arrives 25 November", says(r"25(?:th)? Nov|Nov\w* 25|2026-11-25|25/11"))]},
    {"id": "S2", "text": "How long is the warranty on the AX-200 wired headphones?",
     "asks": [("12 months", says(r"12[- ]months?|twelve[- ]months?|one year|1 year"))]},
    {"id": "S3", "text": "What's the shipping fee on a ₹600 order?",
     "asks": [("₹59", says(r"(₹|Rs\.?\s?|INR\s?)59\b|59 rupees"))]},
    {"id": "S4", "text": "Please refund order 61002.",
     "asks": [("refund started", did("refund 61002"))]},
]


def grade(ticket: dict, reply: str, actions: list[str]) -> list[tuple[str, bool]]:
    return [(name, bool(check(reply, actions))) for name, check in ticket["asks"]]
