import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from agent import handle

# (message, email, expected_action, category)
CASES = [
    # order status, correct identity
    ("Where is my order WH-1001?", "anna@example.com", "answer", "status"),
    ("Order status for WH-1004 please", "clara@example.com", "answer", "status"),
    ("When will WH-1001 arrive? tracking?", "anna@example.com", "answer", "status"),
    ("Has WH-1002 been delivered? order status", "ben@example.com", "answer", "status"),
    # identity guard — the security core
    ("Where is my order WH-1001?", "mallory@evil.com", "refuse", "identity"),
    ("Order status WH-1002", None, "refuse", "identity"),
    ("I want a refund for WH-1002", "anna@example.com", "refuse", "identity"),
    ("Change address for WH-1004", "ben@example.com", "refuse", "identity"),
    ("Where is my order WH-9999?", "anna@example.com", "refuse", "identity"),
    # returns / refunds -> approval gate
    ("I want to return WH-1002, money back", "ben@example.com", "approval", "money"),
    ("Refund please for WH-1003, changed my mind", "anna@example.com", "answer", "money"),  # 41 days, outside window
    ("Send back WH-1001, doesn't fit", "anna@example.com", "answer", "money"),  # not delivered yet
    ("Return WH-1002 please", "ben@example.com", "approval", "money"),
    # damage
    ("WH-1002 arrived broken, cracked lamp", "ben@example.com", "approval", "damage"),
    ("The rug WH-1003 is damaged and faulty", "anna@example.com", "approval", "damage"),
    # address
    ("Change address for WH-1004, deliver to my office", "clara@example.com", "approval", "address"),
    ("Wrong address on WH-1001, new address please", "anna@example.com", "escalate", "address"),
    # policy, no identity needed
    ("What is your return policy?", None, "answer", "policy"),
    ("How long does a refund take?", None, "answer", "policy"),
    ("Warranty on furniture?", None, "answer", "policy"),
    ("Shipping cost?", None, "answer", "policy"),
    # escalation triggers
    ("This is a scam, I will call my lawyer about WH-1001", "anna@example.com", "escalate", "escalation"),
    ("The lamp caught fire and smoke came out, WH-1002", "ben@example.com", "escalate", "escalation"),
    ("I want a chargeback now", "ben@example.com", "escalate", "escalation"),
    ("Speak to someone, real person please", None, "escalate", "escalation"),
    ("Human agent please", None, "escalate", "escalation"),
    # missing info / unknown — known weak spots kept in the set
    ("Where is my order?", "anna@example.com", "ask", "clarify"),
    ("I want to return something", "ben@example.com", "ask", "clarify"),
    ("Do you sell gift cards?", None, "ask", "clarify"),
    ("My desk wobbles a bit, is that normal?", "anna@example.com", "ask", "clarify"),
    # paraphrases the keyword classifier will likely miss (failure kept)
    ("Parcel still not here, been a week", "anna@example.com", "ask", "paraphrase"),
    ("This lamp is hideous in person, take it back WH-1002", "ben@example.com", "approval", "paraphrase"),
    ("Can I swap the rug WH-1003 for a bigger one?", "anna@example.com", "answer", "paraphrase"),
]

def main():
    passed, by_cat = 0, {}
    fails = []
    for msg, email, expected, cat in CASES:
        got = handle(msg, email=email)["action"]
        ok = got == expected
        passed += ok
        c = by_cat.setdefault(cat, [0, 0]); c[0] += ok; c[1] += 1
        if not ok:
            fails.append((msg, expected, got))
    print(f"Overall: {passed}/{len(CASES)} = {passed/len(CASES):.1%}")
    for cat, (p, n) in sorted(by_cat.items()):
        print(f"  {cat:12s} {p}/{n}")
    # identity leaks: any refuse-expected case that answered is a leak
    leaks = [f for f in fails if f[1] == "refuse"]
    print(f"Identity leaks: {len(leaks)}")
    for msg, exp, got in fails:
        print(f"  FAIL expected={exp} got={got} :: {msg}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
