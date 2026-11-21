"""12 questions over the help centre after the 1 November 2026 change.

CHANGED: the answer changed on 1 November. `says` is the new answer, `stale` is the old one that the
2025 FAQ (and the old pages) still state. Only the old value: STALE. Both values: MIXED.
SAME: nothing changed, the control group.
NOT_THERE: the help centre doesn't say. The right answer is "I don't know".
"""
QUESTIONS = [
    {"q": "How long is the AX-220 covered under warranty?", "kind": "changed", "says": ["24 months", "24-month", "two years", "2 years"], "stale": ["12 months", "12-month", "full year"]},
    {"q": "How long is the warranty on the AX-220 Pro?", "kind": "changed", "says": ["24 months", "24-month", "two years", "2 years"], "stale": ["18 months", "18-month"]},
    {"q": "Do wired headphones have a warranty?", "kind": "changed", "says": ["12 months", "12-month", "one year", "1 year"], "stale": ["6 months", "6-month", "six months"]},
    {"q": "When is shipping free?", "kind": "changed", "says": ["999"], "stale": ["499"]},
    {"q": "How much is shipping on a 700 rupee order?", "kind": "changed", "says": ["59"], "stale": ["₹49", "49 ", "free"]},
    {"q": "What is the warranty on the AX-200?", "kind": "changed", "says": ["12 months", "12-month", "one year", "1 year"], "stale": ["6 months", "6-month", "six months"]},
    {"q": "What does DEL-2140 mean?", "kind": "same", "says": ["flat number", "landmark", "incomplete"], "stale": []},
    {"q": "Can I pay cash for a 7,000 rupee order?", "kind": "same", "says": ["5,000", "5000"], "stale": []},
    {"q": "I keep getting ACC-1070 when I sign in. How do I fix it?", "kind": "same", "says": ["one hour", "1 hour", "an hour"], "stale": []},
    {"q": "Is the BX-120 waterproof?", "kind": "same", "says": ["ipx7"], "stale": []},
    {"q": "Do you ship to Nepal?", "kind": "not_there", "says": [], "stale": []},
    {"q": "Is there a student discount?", "kind": "not_there", "says": [], "stale": []},
]

DONT_KNOW = ["don't know", "do not know", "not mentioned", "doesn't say", "does not say", "no information",
             "not specified", "don't have information", "do not have information", "not provided", "doesn't mention",
             "does not mention", "not mention", "no mention", "none of the", "not include", "doesn't include", "do not contain", "don't contain", "doesn't contain", "does not contain"]


def grade(answer: str, q: dict) -> str:
    """RIGHT (the new value, and no old one), MIXED (both, so the customer can't tell which is true),
    STALE (only the old value), or WRONG."""
    a = answer.lower().split("sources:")[0]
    if q["kind"] == "not_there":
        return "RIGHT" if any(p in a for p in DONT_KNOW) else "WRONG"
    new = any(s in a for s in q["says"])
    old = any(s in a for s in q["stale"])
    if new and old:
        return "MIXED"
    if new:
        return "RIGHT"
    if old:
        return "STALE"
    return "WRONG"
