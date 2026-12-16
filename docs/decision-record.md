# Decision record — Warenhaus support agent

**Context.** Fictional retailer, real deployment patterns. Support automation where the risks are data leakage, unapproved refunds, and missed escalation — not answer quality.

## Decisions

1. **Guardrails deterministic, language model optional.** Identity check, approval gate and escalation triggers are code, not prompts. A prompt can be talked out of a rule; an `if` cannot. The LLM, when added, classifies intent and drafts replies *inside* these rails.
2. **Order number ≠ identity.** Checkout-email match required before any order data. This is the single most common real-world support-bot leak.
3. **€50 approval threshold.** Below it, automation saves more than errors cost. Above it, a human confirms. Threshold is a finance decision, not an engineering one — set it with the org, revisit with data.
4. **Escalation beats helpfulness.** Legal/chargeback/safety words route to a human first. A bot that keeps selling during a fire report destroys trust no deflection metric repairs.
5. **Evals include the failures.** Paraphrase cases stay in the set at 1/3. Removing them would raise the score and lower the truth.

## Week one with a real retailer

- Baseline: ticket mix, refund error rate, CSAT by intent — before automating anything.
- Shadow mode: agent drafts, humans send. Measure agreement.
- Ship narrow: order status + policy only. Money intents last.
- Success metric: cost per *resolved* ticket with CSAT held — never deflection alone.
