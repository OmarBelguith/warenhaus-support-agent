"""Claude intent classifier (official Anthropic SDK).

Structured output via output_config.format, so the reply is always JSON that
matches SCHEMA. Effort is set to low: this is a short classification call.
Server-side fallbacks are on, so a policy decline is retried on the fallback
model inside the same call instead of failing the request.
"""
import json
import os

import anthropic

from llm import IntentClassifier, SCHEMA, SYSTEM_PROMPT, parse_label


class AnthropicClassifier(IntentClassifier):
    provider = "anthropic"

    def __init__(self, model=None):
        self.model = model or os.environ.get("WARENHAUS_ANTHROPIC_MODEL", "claude-opus-5-5")
        self.client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or `ant auth login`

    def _call(self, text):
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=1024,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM_PROMPT,
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": SCHEMA},
            },
            messages=[{"role": "user", "content": text}],
        )
        tin, tout = response.usage.input_tokens, response.usage.output_tokens
        if response.stop_reason == "refusal":
            return "unknown", 0.0, tin, tout
        body = next((b.text for b in response.content if b.type == "text"), "{}")
        intent, conf = parse_label(json.loads(body))
        return intent, conf, tin, tout

    def classify(self, text):
        return self._timed(self._call, text)
