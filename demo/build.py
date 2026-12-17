"""Build the static demo: copy the real agent code and the recorded model labels.

    python3 demo/build.py

Writes demo/agent.py, demo/llm.py and demo/data.json. The page runs agent.py in
the browser with Pyodide, so the rules on screen are the repo's rules, not a port.
Model labels are replayed from evals/results/, so the demo makes no API calls.
"""
import json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "evals"))
from agent import redact  # noqa: E402
from run_evals import CASES  # noqa: E402
from heldout import HELDOUT  # noqa: E402

RUNS = [  # (results file, set, model shown in the demo)
    ("anthropic.json", "dev", "Claude Opus 5.5"),
    ("openai.json", "dev", "GPT-6.3 Astra"),
    ("anthropic-heldout.json", "heldout", "Claude Haiku 5.5"),
]


def main():
    out = os.path.dirname(os.path.abspath(__file__))
    for name in ("agent.py", "llm.py"):
        with open(os.path.join(ROOT, "app", name)) as f, open(os.path.join(out, name), "w") as g:
            g.write(f.read())
    cases = [{"set": "dev", "message": m, "email": e, "expected": x, "category": c} for m, e, x, c in CASES]
    cases += [{"set": "heldout", "message": m, "email": e, "expected": x, "category": c} for m, e, x, c in HELDOUT]
    index = {(c["set"], c["message"]): c for c in cases}
    for fname, s, model in RUNS:
        path = os.path.join(ROOT, "evals", "results", fname)
        if not os.path.exists(path):
            continue
        for r in json.load(open(path))["rows"]:
            c = index.get((s, r["message"]))
            if c is None or r["llm_intent"] is None:
                continue
            c.setdefault("labels", {})[model] = {
                "key": redact(r["message"]), "intent": r["llm_intent"],
                "confidence": r["llm_confidence"], "latency_ms": round(r["latency_ms"] or 0),
                "cost_usd": r["cost_usd"]}
    with open(os.path.join(out, "data.json"), "w") as f:
        json.dump({"cases": cases}, f, ensure_ascii=False, indent=0)
    print(f"{len(cases)} cases, {sum('labels' in c for c in cases)} with recorded labels")


if __name__ == "__main__":
    main()
