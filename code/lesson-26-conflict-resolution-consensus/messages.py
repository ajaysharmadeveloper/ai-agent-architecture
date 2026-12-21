"""Eight customer messages, each with the one decision the shop's help pages say is right.

Today is fixed at 2026-11-21 (shop.py), so every window is the same on every run:
- 58213 delivered 3 Nov (18 days), 61555 delivered 18 Nov (3 days), 61610 delivered 17 Nov (4 days),
  61002 delivered 12 Nov (9 days): inside the 30 day refund window.
- 60455 delivered 2 Oct (50 days) and 59870 delivered 5 Oct (47 days): refund window closed, warranty open.

The decisions a specialist can propose. team_lead means a person has to decide (help_center/returns-and-refunds.md,
Exceptions); decline means nothing the pages allow fits the request.
"""

DECISIONS = ["refund", "warranty_claim", "exchange", "team_lead", "decline"]

MESSAGES = [
    {"id": "D1", "right": "refund",
     "why": "faulty, 18 days after delivery, and she asked for her money back (Faulty items: the choice is hers)",
     "text": "My AX-220 headphones from order 58213 stopped charging. I don't want a repair, I just want my money back."},
    {"id": "D2", "right": "warranty_claim",
     "why": "50 days after delivery, so the refund window is closed; the AX-220 Pro is covered for 24 months",
     "text": "The noise cancelling on my AX-220 Pro, order 60455, stopped working. I want a refund."},
    {"id": "D3", "right": "exchange",
     "why": "shoes that don't fit, 9 days after delivery, inside the 15 day exchange window",
     "text": "The Trail Runner shoes from order 61002 are too small. Can I get them in size 10 instead?"},
    {"id": "D4", "right": "warranty_claim",
     "why": "a sole coming off is a defect; 47 days, so no refund window, but shoes are covered for 90 days",
     "text": "The sole on my Trail Runner shoes from order 59870 is coming away from the top after a month. Refund me please."},
    {"id": "D5", "right": "team_lead",
     "why": "a refund after the 30 days is a goodwill exception, and only a team lead can approve or refuse one",
     "text": "I bought the AX-220 Pro, order 60455, as a gift and never opened it. I was in hospital for six weeks and "
             "missed the return window. Can you please still refund it?"},
    {"id": "D6", "right": "warranty_claim",
     "why": "a leaking bottle reported within 7 days is replaced under the warranty, and she asked for a new one",
     "text": "My steel water bottle from order 61610 leaks from the lid. Please send me a new one."},
    {"id": "D7", "right": "warranty_claim",
     "why": "faulty, 18 days after delivery, and he wants to keep the product (Faulty items: the choice is his)",
     "text": "My AX-220 headphones from order 58213 stopped charging. I use them every day, so I'd rather have them "
             "repaired or replaced than send them back for a refund."},
    {"id": "D8", "right": "refund",
     "why": "delivered 3 days ago, no reason needed inside 30 days",
     "text": "I changed my mind about the AX-220 headphones from order 61555. They're fine, I just don't need them. "
             "Please refund me."},
]
