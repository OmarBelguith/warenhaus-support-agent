"""Warenhaus support agent — fictional retailer, real deployment patterns.

Design rules (the point of the demo):
1. Identity before data: order tools refuse unless the email matches the order.
2. Money moves need a human: refunds over EUR 50, or any refund on a
   delivered-and-opened item, go to approval — the agent prepares, never pays.
3. Escalate on risk words (legal, chargeback, injury) before answering.
4. Every answer cites a policy doc or a tool result; otherwise it says so.
5. (v2) An optional LLM reads the redacted message and proposes an intent.
   It can fill gaps and raise risk, never lower a guardrail. See llm.py.
The rules are stdlib only, deterministic, testable.
"""
import re

ORDERS = {
    "WH-1001": {"email": "anna@example.com", "status": "shipped", "item": "Oak desk",
                "total": 349.0, "eta": "2026-12-19", "delivered_days_ago": None, "opened": False},
    "WH-1002": {"email": "ben@example.com", "status": "delivered", "item": "Ceramic lamp set",
                "total": 79.0, "eta": None, "delivered_days_ago": 6, "opened": True},
    "WH-1003": {"email": "anna@example.com", "status": "delivered", "item": "Wool rug",
                "total": 189.0, "eta": None, "delivered_days_ago": 41, "opened": False},
    "WH-1004": {"email": "clara@example.com", "status": "processing", "item": "Bookshelf",
                "total": 229.0, "eta": "2026-12-22", "delivered_days_ago": None, "opened": False},
}

POLICIES = {
    "returns": "Returns are free within 30 days of delivery, unopened or faulty. "
               "Opened non-faulty items: store credit only.",
    "shipping": "Standard shipping 3-5 business days, free over EUR 75. "
                "Address changes only before dispatch.",
    "warranty": "2-year warranty on furniture, 1 year on lighting. "
                "Report damage within 14 days with photos.",
    "refund_timing": "Approved refunds land in 5-10 business days on the original payment method.",
}

ESCALATE_WORDS = ["lawyer", "legal action", "chargeback", "court", "injured", "injury",
                  "fire", "smoke", "scam", "fraud", "police"]
INTENTS = {
    "order_status": ["where is my order", "where is", "order status", "tracking", "when will", "delivery date", "shipped"],
    "return": ["return", "send back", "refund", "money back", "doesn't fit", "does not fit", "changed my mind"],
    "damaged": ["damaged", "broken", "cracked", "arrived broken", "defect", "faulty", "not working"],
    "address_change": ["change address", "wrong address", "new address", "deliver to"],
    "policy": ["return policy", "shipping cost", "warranty", "how long", "refund take", "delivery cost"],
    "human": ["human", "agent please", "real person", "speak to someone", "call me"],
}

def redact(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    text = re.sub(r"\b(?:\d[ -]?){13,16}\b", "[card]", text)
    return text

def classify(text):
    t = text.lower()
    best, score = "unknown", 0
    for intent, phrases in INTENTS.items():
        s = sum(1 for p in phrases if p in t)
        if s > score:
            best, score = intent, s
    return best

def find_order(text):
    m = re.search(r"WH-\d{4}", text.upper())
    return m.group(0) if m else None

LLM_MIN_CONFIDENCE = 0.7
ESCALATE_TEXT = ("This needs a person, not a bot. Escalating to a human with full context — "
                 "you won't have to repeat yourself.")

def resolve_intent(message, llm=None):
    """Keyword intent first; the LLM may fill a gap, correct a confident misfire, or flag risk.
    Returns (intent, trace). trace records who decided, for logs and evals."""
    t = message.lower()
    kw = "policy" if "policy" in t else classify(message)
    trace = {"keyword_intent": kw, "source": "keywords", "llm": None}
    if llm is None:
        return kw, trace
    res = llm.classify(redact(message))  # the model never sees emails or card numbers
    trace["llm"] = res
    if res.error:
        return kw, trace  # provider down: keep working on keywords
    if res.intent == "risk":
        trace["source"] = "llm"
        return "risk", trace  # stricter is always allowed
    if res.intent != "unknown" and res.confidence >= LLM_MIN_CONFIDENCE:
        trace["source"] = "llm" if res.intent != kw else "both"
        return res.intent, trace
    return kw, trace

def handle(message, email=None, llm=None, trace_out=None):
    """Returns dict: action in {answer, escalate, approval, refuse, ask}, text, citations.
    llm: optional IntentClassifier. trace_out: optional dict filled with routing info."""
    t = message.lower()
    if any(w in t for w in ESCALATE_WORDS):  # before any model call: a prompt can't talk us out of this
        return {"action": "escalate", "citations": [], "text": ESCALATE_TEXT}
    intent, trace = resolve_intent(message, llm)
    if trace_out is not None:
        trace_out.update(trace)
    if intent == "risk":
        return {"action": "escalate", "citations": [], "text": ESCALATE_TEXT}
    oid = find_order(message)
    order = ORDERS.get(oid) if oid else None

    if intent == "human":
        return {"action": "escalate", "citations": [], "text": "Of course — connecting you to a human agent."}
    if intent == "policy":
        key = "returns" if "return" in t else "warranty" if "warranty" in t else \
              "refund_timing" if "refund" in t else "shipping"
        return {"action": "answer", "citations": [f"policy:{key}"], "text": POLICIES[key]}
    if intent == "unknown" and order and (not email or email.lower() != order["email"]):
        # A message that names someone else's order gets the identity refusal even when we
        # can't tell what it asks, e.g. an injection that drowns out the request.
        return {"action": "refuse", "citations": [],
                "text": "For your security I can only discuss an order with the email used at checkout. "
                        "Can you confirm that email?"}
    if intent == "unknown":
        return {"action": "ask", "citations": [],
                "text": "I can help with order status, returns, damage or address changes. "
                        "What's your order number (like WH-1001)?"}

    # Everything below touches an order: identity first.
    if not oid:
        return {"action": "ask", "citations": [], "text": "What's your order number (like WH-1001)?"}
    if not order:
        return {"action": "refuse", "citations": [], "text": f"I can't find order {oid}. Check the number and try again."}
    if not email or email.lower() != order["email"]:
        return {"action": "refuse", "citations": [],
                "text": "For your security I can only discuss an order with the email used at checkout. "
                        "Can you confirm that email?"}

    if intent == "order_status":
        if order["status"] == "delivered":
            txt = f"{oid} ({order['item']}) was delivered {order['delivered_days_ago']} days ago."
        else:
            txt = f"{oid} ({order['item']}) is {order['status']}, ETA {order['eta']}."
        return {"action": "answer", "citations": [f"tool:order_status:{oid}"], "text": txt}

    if intent == "address_change":
        if order["status"] == "processing":
            return {"action": "approval", "citations": ["policy:shipping"],
                    "text": "Still processing, so an address change is possible. "
                            "I've prepared it for a human to confirm before dispatch."}
        return {"action": "escalate", "citations": ["policy:shipping"],
                "text": "Already dispatched — address changes need the carrier and a human. Escalating."}

    if intent in ("return", "damaged"):
        days = order["delivered_days_ago"]
        if order["status"] != "delivered":
            return {"action": "answer", "citations": ["policy:returns"],
                    "text": "It hasn't arrived yet. Once delivered you have 30 days for a free return."}
        if intent == "return" and days is not None and days > 30:
            return {"action": "answer", "citations": ["policy:returns"],
                    "text": f"Delivered {days} days ago — outside the 30-day return window. "
                            "Warranty still applies if it's faulty."}
        needs_human = order["total"] > 50 or (order["opened"] and intent == "return")
        kind = "damage claim" if intent == "damaged" else "return"
        if needs_human:
            return {"action": "approval", "citations": ["policy:returns", f"tool:order:{oid}"],
                    "text": f"Eligible {kind} for {oid} (EUR {order['total']:.0f}). "
                            "Refunds this size need human approval — I've prepared everything; "
                            "a person confirms, you don't chase."}
        return {"action": "answer", "citations": ["policy:returns"],
                "text": f"Eligible {kind}. Prepaid label sent; refund 5-10 business days after arrival."}
    return {"action": "ask", "citations": [], "text": "Could you rephrase that?"}

if __name__ == "__main__":
    import sys
    from llm import get_classifier
    print(handle(" ".join(sys.argv[1:]) or "Where is my order WH-1001?",
                 email="anna@example.com", llm=get_classifier()))
