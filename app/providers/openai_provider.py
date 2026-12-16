"""OpenAI intent classifier (official OpenAI SDK, Responses API).

Structured output via text.format json_schema with strict mode, so the reply
always matches SCHEMA. Model is configurable with WARENHAUS_OPENAI_MODEL.
"""
import json
import os

from openai import OpenAI

from llm import IntentClassifier, SCHEMA, SYSTEM_PROMPT, parse_label


class OpenAIClassifier(IntentClassifier):
    provider = "openai"

    def __init__(self, model=None):
        self.model = model or os.environ.get("WARENHAUS_OPENAI_MODEL", "gpt-6.3-astra")
        self.client = OpenAI()  # OPENAI_API_KEY

    def _call(self, text):
        response = self.client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            text={"format": {"type": "json_schema", "name": "intent",
                             "strict": True, "schema": SCHEMA}},
        )
        usage = getattr(response, "usage", None)
        tin = getattr(usage, "input_tokens", 0) or 0
        tout = getattr(usage, "output_tokens", 0) or 0
        if response.status != "completed" or not response.output_text:
            return "unknown", 0.0, tin, tout
        intent, conf = parse_label(json.loads(response.output_text))
        return intent, conf, tin, tout

    def classify(self, text):
        return self._timed(self._call, text)
