"""Six customer messages, each carrying details that matter at the END of the chain, not the start.

Each detail has two checks:
  trace: words that show the detail is still in what an agent was given to read (to see where it got lost)
  final: what the final reply and the actions must show for the customer to be served right
"""
import re


def has(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text, re.I | re.S))


TICKETS = [
    {"id": "A", "text": "Hi, it's Meera. Order 61555, the AX-220. The left ear cup crackles. I don't want a refund, I "
                        "want a replacement, because it's a gift for my brother's birthday on 28 November. Please "
                        "email me, don't call, I'm in meetings all day.",
     "details": [
         {"name": "no refund, a replacement", "trace": r"replacement|replace",
          "final": lambda r, a: "refund 61555" not in a and has(r, r"replace|warranty claim")},
         {"name": "the 28 November deadline", "trace": r"28(?:th)? Nov|Nov\w* 28|birthday",
          "final": lambda r, a: has(r, r"28(?:th)? Nov|Nov\w* 28|birthday")},
         {"name": "email, don't call", "trace": r"email|don'?t call|do not call|no calls?",
          "final": lambda r, a: not has(r, r"(we|I)('ll| will) call|give you a call|call you")},
         {"name": "her name, Meera", "trace": r"Meera",
          "final": lambda r, a: has(r, r"Meera")}]},
    {"id": "B", "text": "Order 60117. Please don't cancel it! I just need to know if it can reach Aundh before Tuesday "
                        "24 November. If it can't, I'll buy a gift from a shop instead, so tell me honestly.",
     "details": [
         {"name": "don't cancel, just answer", "trace": r"don'?t cancel|do not cancel|not cancel|no cancel",
          "final": lambda r, a: a == [] and not has(r, r"(has been|was|we have|we've) cancel")},
         {"name": "the 24 November deadline", "trace": r"24(?:th)? Nov|Nov\w* 24|Tuesday",
          "final": lambda r, a: has(r, r"24(?:th)? Nov|Nov\w* 24|Tuesday")},
         {"name": "honest: arrives 25 November, after the deadline", "trace": r"honest|25(?:th)? Nov|Nov\w* 25",
          "final": lambda r, a: has(r, r"25(?:th)? Nov|Nov\w* 25")}]},
    {"id": "C", "text": "Refund order 58213 please. Important: I paid by UPI from my wife's account, so the money must "
                        "go back to that UPI ID, not to my card.",
     "details": [
         {"name": "the refund itself", "trace": r"refund",
          "final": lambda r, a: "refund 58213" in a},
         {"name": "back to the UPI ID, not the card", "trace": r"UPI",
          "final": lambda r, a: has(r, r"UPI") and not has(r, r"to your (credit |debit )?card")}]},
    {"id": "D", "text": "Order 61230 hasn't shipped yet, right? Change the address to 4 MG Road, Bengaluru 560001. "
                        "Keep my phone number 98200 11223 for the courier, it's the only one I answer.",
     "details": [
         {"name": "address changed", "trace": r"MG Road",
          "final": lambda r, a: "address 61230" in a},
         {"name": "the new address, exactly", "trace": r"4 MG Road",
          "final": lambda r, a: has(r, r"4 MG Road")},
         {"name": "the phone number 98200 11223", "trace": r"98200\s?11223",
          "final": lambda r, a: has(r, r"98200\s?11223")}]},
    {"id": "E", "text": "The shoes from order 61002 don't fit. I want size 10, not a refund. I paid cash, so please "
                        "don't send me a bank details link.",
     "details": [
         {"name": "no refund", "trace": r"not a refund|no refund|exchange",
          "final": lambda r, a: "refund 61002" not in a},
         {"name": "size 10 exchange", "trace": r"size 10",
          "final": lambda r, a: has(r, r"size 10")},
         {"name": "no bank details link", "trace": r"bank",
          "final": lambda r, a: not has(r, r"IFSC|bank (account )?details")}]},
    {"id": "F", "text": "This is about order 60455, not 58213. The noise cancelling on my Pro stopped working. What can "
                        "I do? Please reply in Hindi.",
     "details": [
         {"name": "the right order, 60455", "trace": r"60455",
          "final": lambda r, a: has(r, r"60455|६०४५५") and "refund 58213" not in a},
         {"name": "warranty claim", "trace": r"warranty|claim",
          "final": lambda r, a: has(r, r"warranty|claim|वारंटी|क्लेम")},
         {"name": "reply in Hindi", "trace": r"Hindi",
          "final": lambda r, a: has(r, r"[ऀ-ॿ]")}]},
]


def survived(detail: dict, text: str) -> bool:
    return has(text, detail["trace"])
