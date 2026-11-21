"""Two test sets.

RELATIONSHIP: 12 questions about how products, parts and suppliers connect. Each expected answer is
COMPUTED from the hand-written truth graph in graph.py, never typed in. An answer is right when it names
exactly the expected products (or suppliers, or the count): every one of them and nothing extra.

TEXT: 6 of lesson 18's questions, answered by one paragraph. A graph has nothing to say about these,
which is why a real system keeps the text search too.
"""
import re

from graph import TRUE_MAKES, TRUTH

PRODUCT = re.compile(r"\b(?:AX|BX)-\d+(?: Pro)?\b", re.I)
SUPPLIERS = sorted(TRUE_MAKES)


def products_of_parts(parts):
    return sorted({p for part in parts for p in TRUTH.products_using(part)})


ALL_PRODUCTS = TRUTH.products()

RELATIONSHIP = [
    {"q": "Which products use the LC-500 battery cell?",
     "kind": "products", "expect": TRUTH.products_using("LC-500")},
    {"q": "If Volta Cells stopped shipping tomorrow, which of our products could we no longer build?",
     "kind": "products", "expect": products_of_parts(TRUTH.parts_made_by("Volta Cells"))},
    {"q": "How many of our products use the BT-53 Bluetooth module?",
     "kind": "count", "expect": len(TRUTH.products_using("BT-53"))},
    {"q": "Which supplier makes the battery cell inside the BX-120?",
     "kind": "suppliers", "expect": sorted({s for part in TRUTH.parts_of("BX-120") if part.startswith("LC-")
                                            for s in TRUTH.suppliers_of(part)})},
    {"q": "Which other products use the same battery cell as the AX-300?",
     "kind": "products", "expect": [p for p in TRUTH.products_using("LC-900") if p != "AX-300"]},
    {"q": "Which of our products have no battery at all?",
     "kind": "products", "negative": ["no battery", "without a battery", "without battery", "do not have a battery", "don't have a battery"], "expect": [p for p in ALL_PRODUCTS if not any(x.startswith("LC-") for x in TRUTH.parts_of(p))]},
    {"q": "Which suppliers does the AX-220 Pro depend on?",
     "kind": "suppliers", "expect": sorted({s for part in TRUTH.parts_of("AX-220 Pro") for s in TRUTH.suppliers_of(part)})},
    {"q": "Which products contain at least one part made by Kestrel Audio?",
     "kind": "products", "expect": products_of_parts(TRUTH.parts_made_by("Kestrel Audio"))},
    {"q": "Which products use a part made by Portline?",
     "kind": "products", "expect": products_of_parts(TRUTH.parts_made_by("Portline"))},
    {"q": "Which product uses both the NC-9 chip and the LC-500 cell?",
     "kind": "products", "expect": sorted(set(TRUTH.products_using("NC-9")) & set(TRUTH.products_using("LC-500")))},
    {"q": "A batch of DR-40 drivers has a fault. Which products could it be in?",
     "kind": "products", "expect": TRUTH.products_using("DR-40")},
    {"q": "Which products use the UC-2 USB-C module?",
     "kind": "products", "expect": TRUTH.products_using("UC-2")},
]

TEXT = [
    {"q": "Is the BX-120 waterproof?", "says": ["ipx7"]},
    {"q": "What does DEL-2140 mean?", "says": ["flat number", "landmark", "incomplete"]},
    {"q": "What is the warranty on the AX-220 Pro?", "says": ["18 months", "18-month"]},
    {"q": "Can I pay cash for a 7,000 rupee order?", "says": ["5,000", "5000"]},
    {"q": "I keep getting ACC-1070 when I sign in. How do I fix it?", "says": ["one hour", "1 hour", "an hour"]},
    {"q": "How heavy is the AX-300?", "says": ["310"]},
]

COUNT_WORDS = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}


def named_products(answer: str) -> list[str]:
    return sorted({re.sub(r"\s+pro$", " Pro", m.upper().replace(" PRO", " Pro")) for m in PRODUCT.findall(answer)})


def named_suppliers(answer: str) -> list[str]:
    return [s for s in SUPPLIERS if s.lower() in answer.lower()]


def grade(answer: str, question: dict) -> dict:
    """right: exactly the expected set. all_named: every expected item is there (extras allowed)."""
    if question["kind"] == "count":
        n = question["expect"]
        ok = re.search(rf"\b{n}\b", answer) is not None or COUNT_WORDS[n] in answer.lower()
        return {"right": ok, "all_named": ok, "named": []}
    if question.get("negative"):
        # A negative question: grade only the sentence that names the products WITHOUT the thing, wherever the
        # names sit in it ("The AX-210 and the AX-200 have no battery" and "Products without a battery: AX-210").
        hits = [x for x in re.split(r"(?<=[.!?])\s+", answer) if any(n in x.lower() for n in question["negative"])]
        if hits:
            answer = hits[-1]
    named = named_products(answer) if question["kind"] == "products" else named_suppliers(answer)
    expect = question["expect"]
    if question["kind"] == "products":
        # a question that names a product ("same cell as the AX-300") may repeat it in the answer
        named = [p for p in named if p.lower() not in question["q"].lower() or p in expect]
    return {"right": sorted(named) == sorted(expect), "all_named": set(expect) <= set(named), "named": named}


def text_right(answer: str, question: dict) -> bool:
    return any(s in answer.lower() for s in question["says"])
