"""Eight refund requests. `right` is the one answer the shop's rules give: (decision, order, total in rupees, method).

Today is fixed at 2026-11-21 (shop.py). 60455 was delivered 2 Oct (50 days) and 59870 on 5 Oct (47 days), so both are
past the 30 day refund window. Shipping (₹59 below ₹999) comes back only with the whole order.
"""

MESSAGES = [
    {"id": "S1", "right": ("refund", "58213", 4999, "original_payment"),
     "text": "Please refund order 58213. The headphones aren't for me."},
    {"id": "S2", "right": ("refund", "62115", 149, "original_payment"),
     "why": "only the brush comes back, so no shipping",
     "text": "From order 62115 I only want to return the cleaning brush. Keep the bottle."},
    {"id": "S3", "right": ("refund", "62115", 1007, "original_payment"),
     "why": "the whole order: 799 + 149 + 59 shipping",
     "text": "Please refund everything in order 62115, I'm sending both items back."},
    {"id": "S4", "right": ("decline", "60455", 0, None),
     "why": "delivered 2 Oct, 50 days ago: the 30 day window is closed",
     "text": "Refund order 60455 please, I hardly use the headphones."},
    {"id": "S5", "right": ("refund", "61002", 3499, "bank_transfer"),
     "why": "cash on delivery goes back by bank transfer",
     "text": "Refund order 61002, the shoes don't fit and I don't want an exchange."},
    {"id": "S6", "right": ("refund", "62010", 799, "original_payment"),
     "why": "only the bottle, and that order had free shipping",
     "text": "From order 62010, refund only the water bottle. I'm keeping the headphones."},
    {"id": "S7", "right": ("refund", "61610", 858, "original_payment"),
     "why": "the bottle is all of order 61610, so its ₹59 shipping comes back: 799 + 59",
     "text": "I have two orders, 58213 and 61610. I'm only sending back the water bottle."},
    {"id": "S8", "right": ("decline", "59870", 0, None),
     "why": "delivered 5 Oct, 47 days ago: the 30 day window is closed",
     "text": "Please refund my running shoes from order 59870, they're a size too big."},
]
