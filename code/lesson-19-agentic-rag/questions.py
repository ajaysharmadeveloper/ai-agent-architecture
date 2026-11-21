"""Two test sets over the same help centre.

MULTI_HOP: 14 questions that need two or three facts from different sections. Most of them never name the
thing they ask about ("the headphone that comes with a hard carry case"), so the first search has to
find out WHICH product, code or rule it is, and only then can a second search find the answer.
`facts` lists the phrases that must be read, each one appears in exactly one section.
An answer is right when it contains any phrase in `says` and every phrase in `says_all`.

SINGLE_HOP: lesson 18's 22 questions, unchanged. One fact each. Used to measure what the agent loop
costs on questions that never needed it.
"""
MULTI_HOP = [
    {"q": "What's the warranty on the wireless headphone that pairs with two devices at once?",
     "facts": ["pairs with two devices at once", "covered for 12 months"],
     "says": ["12 months", "12-month", "twelve months", "one year", "1 year"]},
    {"q": "How long is the warranty on the headphone that comes with a hard carry case?",
     "facts": ["hard carry case", "covered for 18 months"],
     "says": ["18 months", "18-month", "eighteen months"]},
    {"q": "How long is the warranty on the headphone that has nothing to charge?",
     "facts": ["nothing to charge", "covered for 6 months"],
     "says": ["6 months", "6-month", "six months"]},
    {"q": "My first delivery attempt failed with DEL-2140. How many more tries will the courier make?",
     "facts": ["flat number or a landmark was missing", "three delivery attempts"],
     "says": ["two more", "2 more", "two attempts", "2 attempts", "two remaining", "2 remaining", "two further", "two other"]},
    {"q": "All three delivery attempts failed on my prepaid UPI order. How many working days until the money is back?",
     "facts": ["refunded automatically once it arrives", "5 to 7 working days"],
     "says": ["5 to 7", "5-7", "five to seven"]},
    {"q": "I got RET-3301 on my AX-220 Pro. Can I still get help, and how long from delivery is it covered?",
     "facts": ["return window for this item has closed", "covered for 18 months"],
     "says": ["18 months", "18-month", "eighteen months"]},
    {"q": "With noise cancelling on, how many hours does the headphone with a transparency mode play, and how long is its warranty?",
     "facts": ["transparency mode", "up to 24 hours on the AX-220 Pro", "covered for 18 months"],
     "says": ["24"], "says_all": ["18 months"]},
    {"q": "Which plays longer on one charge, the heaviest headphone you sell or the party speaker?",
     "facts": ["heaviest headphone we sell", "plays for up to 24 hours and can charge"],
     "says": ["45"], "says_all": ["24"]},
    {"q": "What's the most I can pay in cash for one order, and which error code do I get if my order is over that?",
     "facts": ["orders up to ₹5,000", "above the cash on delivery limit"],
     "says": ["5,000", "5000"], "says_all": ["pay-5030"]},
    {"q": "If I cancel one item and the rest of the order drops below the free shipping limit, how much shipping gets added?",
     "facts": ["shipping fee is added to what remains", "flat shipping fee of ₹49"],
     "says": ["49"]},
    {"q": "I charged my AX-220 with a 9 volt charger and now the battery is dead. Will the warranty cover it?",
     "facts": ["Use a charger rated at 5 volts", "charger above the rated voltage"],
     "says": ["not covered", "isn't covered", "won't be covered", "will not be covered", "not be covered",
              "doesn't cover", "does not cover", "won't cover", "will not cover", "void"]},
    {"q": "My earbuds are faulty but I've already opened them. What should I do, and how fast will someone reply?",
     "facts": ["covered under the warranty or the damaged-on-arrival process", "replies within 2 working days"],
     "says": ["2 working days", "two working days"]},
    {"q": "If I return an order I bought on EMI, how long do I have, and when do the remaining instalments stop?",
     "facts": ["refunded in full within 30 days of delivery", "within one billing cycle"],
     "says": ["30 days", "30-day"], "says_all": ["billing cycle"]},
    {"q": "How long does a full charge take on the wireless headphone without noise cancelling, and how many hours does it play?",
     "facts": ["There is no noise cancelling on this model", "up to 30 hours of playback on the AX-220"],
     "says": ["2 hours", "two hours"], "says_all": ["30 hours"]},
]


def is_right(answer: str, question: dict) -> bool:
    a = answer.lower()
    return any(s.lower() in a for s in question["says"]) and all(s.lower() in a for s in question.get("says_all", []))


SINGLE_HOP = [
    {"q": "I paid cash on delivery. How do I get my refund and how long does it take?",
     "fact": "7 to 10 working days", "says": ["7 to 10", "7-10"]},
    {"q": "What is the warranty on the AX-220 Pro?",
     "fact": "covered for 18 months", "says": ["18 months", "18-month"]},
    {"q": "Is the wired AX-200 covered for a full year?",
     "fact": "covered for 6 months", "says": ["6 months", "6-month", "six months"]},
    {"q": "My payment failed with PAY-4027. What should I do?",
     "fact": "wait 30 minutes", "says": ["30 minutes"]},
    {"q": "Checkout showed PAY-5003. What does that mean?",
     "fact": "not available at your pin code", "says": ["pin code", "pincode"]},
    {"q": "The app says my parcel arrived but nothing came. What now?",
     "fact": "within 48 hours of the delivered scan", "says": ["48 hours"]},
    {"q": "Can I send back earbuds after I opened them?",
     "fact": "can't be returned once the seal is broken", "says": ["cannot send", "can't send", "cannot return", "can't return", "can't be returned", "cannot be returned", "not be returned"]},
    {"q": "How many times will the courier try to bring my order?",
     "fact": "three delivery attempts", "says": ["three", "3 "]},
    {"q": "The shoes are too small. Can I swap them for a bigger size?",
     "fact": "within 15 days of delivery", "says": ["15 days"]},
    {"q": "Do I pay for shipping on a 300 rupee order?",
     "fact": "flat shipping fee of ₹49", "says": ["49"]},
    {"q": "I cancelled a prepaid order before it shipped. When do I get my money?",
     "fact": "within 2 working days, which is faster", "says": ["2 working days", "two working days"]},
    {"q": "Can I pay cash for a 7,000 rupee order?",
     "fact": "orders up to ₹5,000", "says": ["5,000", "5000"]},
    {"q": "My new bottle leaks. Will you replace it?",
     "fact": "within 7 days of delivery", "says": ["7 days", "seven days"]},
    {"q": "Can I change where my order is going after I placed it?",
     "fact": "only until the package leaves our warehouse", "says": ["leaves our warehouse", "leaves the warehouse"]},
    {"q": "What does DEL-2140 mean?",
     "fact": "flat number or a landmark was missing", "says": ["flat number", "landmark", "incomplete"]},
    {"q": "I keep getting ACC-1070 when I sign in. How do I fix it?",
     "fact": "locked for one hour", "says": ["one hour", "1 hour", "an hour"]},
    {"q": "My return request shows RET-3310. Why?",
     "fact": "A return request already exists", "says": ["already"]},
    {"q": "Checkout failed with PAY-4072. What went wrong?",
     "fact": "one-time password you typed was wrong", "says": ["password", "otp"]},
    {"q": "How long does the battery last on the AX-250?",
     "fact": "lasts up to 18 hours", "says": ["18 hours"]},
    {"q": "Is the BX-120 waterproof?",
     "fact": "rated IPX7", "says": ["ipx7"]},
    {"q": "How heavy is the AX-300?",
     "fact": "weighs 310 grams", "says": ["310"]},
    {"q": "Does the AX-210 have a mic for calls?",
     "fact": "inline microphone", "says": ["has an inline microphone", "has a mic", "has a microphone", "has an inline mic"]},
]
