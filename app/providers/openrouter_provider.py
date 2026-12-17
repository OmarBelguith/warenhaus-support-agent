"""Run either provider's model through OpenRouter (one key, one bill).

Set WARENHAUS_VIA=openrouter and OPENROUTER_API_KEY. `--llm anthropic` then
calls anthropic/<WARENHAUS_ANTHROPIC_MODEL> and `--llm openai` calls
openai/<WARENHAUS_OPENAI_MODEL>, both over OpenRouter's OpenAI-compatible
Chat Completions API with a strict JSON schema. Calls are paced to
WARENHAUS_RPM (default 18; new OpenRouter accounts get 20/min on some models)
and a 429 is retried, so rate limits don't show up as fake keyword fallbacks.
Latency is the successful attempt only, not the wait. Reasoning effort is low:
this is a short classification call. Cost comes from OpenRouter's own usage
accounting (what was actually billed), not from a local price table.
"""
import json
import os
import time

from openai import OpenAI

from llm import IntentClassifier, SCHEMA, SYSTEM_PROMPT, parse_label

DEFAULT_MODELS = {
    "anthropic": "claude-opus-5-5",
    "openai": "gpt-6.3-astra",
}


def openrouter_id(provider, model):
    # OpenRouter ids use dots for versions: claude-opus-5-5 -> anthropic/claude-opus-5.5
    if provider == "anthropic" and model.startswith("claude-"):
        name, _, ver = model.rpartition("-")
        if ver.isdigit() and name[-1].isdigit():
            model = f"{name}.{ver}"
    return model if "/" in model else f"{provider}/{model}"


class OpenRouterClassifier(IntentClassifier):
    def __init__(self, provider, model=None):
        self.provider = provider
        env = f"WARENHAUS_{provider.upper()}_MODEL"
        self.model = openrouter_id(provider, model or os.environ.get(env, DEFAULT_MODELS[provider]))
        self.effort = os.environ.get("WARENHAUS_EFFORT", "low")
        self.client = OpenAI(base_url="https://openrouter.ai/api/v1",
                             api_key=os.environ.get("OPENROUTER_API_KEY"))
        self.billed_usd = 0.0

    def _call(self, text):
        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=1024,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            response_format={"type": "json_schema", "json_schema": {
                "name": "intent", "strict": True, "schema": SCHEMA}},
            extra_body={"reasoning": {"effort": self.effort}, "usage": {"include": True},
                        "provider": {"require_parameters": True}},
        )
        usage = response.usage
        tin = getattr(usage, "prompt_tokens", 0) or 0
        tout = getattr(usage, "completion_tokens", 0) or 0
        self._last_cost = getattr(usage, "cost", None)
        content = response.choices[0].message.content if response.choices else None
        if not content:
            return "unknown", 0.0, tin, tout
        intent, conf = parse_label(json.loads(content))
        return intent, conf, tin, tout

    def _pace(self):
        gap = 60.0 / float(os.environ.get("WARENHAUS_RPM", "18"))
        wait = getattr(self, "_next_at", 0.0) - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._next_at = time.monotonic() + gap

    def classify(self, text):
        for attempt in range(4):
            self._pace()
            self._last_cost = None
            res = self._timed(self._call, text)
            if not (res.error and res.error.startswith("RateLimitError")) or attempt == 3:
                break
            time.sleep(15 * (attempt + 1))
        if self._last_cost is not None:
            res.cost_usd = float(self._last_cost)
            self.billed_usd += res.cost_usd
        return res
