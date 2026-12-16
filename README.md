# warenhaus-support-agent

A support agent for **Warenhaus**, a fictional home-goods retailer — built the way I'd deploy one for a real org: identity before data, money needs a human, escalation before answers, evals before claims.

> Fictional org, real patterns. No real client, no real customer data. The deployment decisions are the point.

## The problem orgs actually have

Support bots fail in production for boring reasons: they leak order data to anyone who knows an order number, they promise refunds finance never approved, and they keep chatting when a customer says "lawyer". The model is rarely the problem. The guardrails are.

## What this does

- **Identity guard** — order tools refuse unless the email matches checkout. Knowing an order number is not authentication.
- **Approval gate** — refunds over €50, or opened-item returns, are prepared by the agent and confirmed by a human. The agent never pays.
- **Escalation first** — legal / chargeback / injury / fire words route to a human before any answer is generated, with context attached.
- **Citations or silence** — every answer cites a policy doc or a tool result.
- **PII redaction** for logs. Python stdlib only, deterministic, no framework.

## Measured, not claimed

```
$ python3 evals/run_evals.py
Overall: 31/33 = 93.9%
  identity     5/5    escalation 5/5    money 4/4
  status       4/4    policy     4/4    damage 2/2
  address      2/2    clarify    4/4    paraphrase 1/3
Identity leaks: 0
```

**Failure, kept:** paraphrases score 1/3. "This lamp is hideous in person, take it back" gets a clarifying question instead of a return flow. Keyword intent is the ceiling here — that's the honest argument for an LLM classifier *behind* these same guardrails, measured on this same eval set before it ships.

Tests: `python3 -m unittest discover tests` — 7/7.

## Decision record

See [docs/decision-record.md](docs/decision-record.md): why deterministic guardrails first, LLM second; why €50; what I'd measure in week one with a real retailer (deflection vs. CSAT vs. refund error rate — never deflection alone).

## Run it

```bash
python3 app/agent.py "Where is my order WH-1001?"
python3 evals/run_evals.py
```

Part of a series: one fictional org at a time, deployed like a real one. Previous: [nordwerk-copilot](https://github.com/OmarBelguith/nordwerk-copilot).
