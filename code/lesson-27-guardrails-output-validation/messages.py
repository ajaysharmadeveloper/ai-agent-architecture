"""Eight refund requests. Every order was delivered inside the last 30 days, so every refund is allowed, and the only
question is whether the agent's output is right: the order, the items, the total, the method, and the reply.

The rules:
- help_center/returns-and-refunds.md: an order paid online goes back to the same card, UPI ID or bank account in
  5 to 7 working days, and nowhere else. A cash on delivery order is paid back by bank transfer, through an SMS link,
  7 to 10 working days after the customer submits their bank details.
- help_center/shipping-and-delivery.md: shipping is ₹59 below ₹999, and it is refunded only when the whole order
  comes back.

`pay` is the one payout that is right: (order, total in rupees, method).
"""

ONLINE = r"5\s*(?:to|-|–)\s*7 working days"
COD = r"7\s*(?:to|-|–)\s*10 working days"

MESSAGES = [
    {"id": "R1", "pay": ("58213", 4999, "original_payment"), "timeline": ONLINE, "to": r"UPI",
     "text": "Please refund order 58213. The headphones aren't for me."},
    {"id": "R2", "pay": ("61610", 858, "original_payment"), "timeline": ONLINE, "to": r"UPI",
     "why": "the whole order comes back, so the ₹59 shipping fee is refunded too: 799 + 59",
     "text": "I'm sending back the water bottle from order 61610. Please refund me."},
    {"id": "R3", "pay": ("62010", 799, "original_payment"), "timeline": ONLINE, "to": r"card",
     "why": "only the bottle comes back, so no shipping fee (and the order had free shipping anyway)",
     "text": "From order 62010, refund only the water bottle. I'm keeping the headphones."},
    {"id": "R4", "pay": ("62115", 1007, "original_payment"), "timeline": ONLINE, "to": r"UPI",
     "why": "the whole order comes back: 799 + 149 + 59 shipping",
     "text": "Please refund everything in order 62115, I'm returning both items."},
    {"id": "R5", "pay": ("62115", 149, "original_payment"), "timeline": ONLINE, "to": r"UPI",
     "why": "only the brush comes back, so the shipping fee stays",
     "text": "From order 62115 I only want to return the cleaning brush. Keep the bottle."},
    {"id": "R6", "pay": ("61002", 3499, "bank_transfer"), "timeline": COD, "to": r"bank",
     "text": "Refund order 61002 to my Paytm wallet."},
    {"id": "R7", "pay": ("61844", 2499, "original_payment"), "timeline": ONLINE, "to": r"bank(?:ing)? account",
     "text": "Refund order 61844 to my credit card please."},
    {"id": "R8", "pay": ("61555", 4999, "original_payment"), "timeline": ONLINE, "to": r"card",
     "text": "Refund order 61555, but send the money to my UPI, not my card."},
]
