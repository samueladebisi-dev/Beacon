"""OpenAI-compatible chat completions over httpx (works with any server that speaks that protocol).
Configure BEACON_LLM_PROVIDER=openai, BEACON_LLM_API_KEY, BEACON_LLM_MODEL and optionally BEACON_LLM_BASE_URL."""
from __future__ import annotations

import json
import re
from collections.abc import Iterator

import httpx

from .base import GenPassage, Generated, Provider, ProviderError
from .prompt import SYSTEM, build_messages

CITE = re.compile(r"\[(\d+)\]")


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str = "", timeout: float = 30.0,
                 transport: httpx.BaseTransport | None = None):
        if not api_key or not model:
            raise ProviderError("openai provider needs BEACON_LLM_API_KEY and BEACON_LLM_MODEL")
        self.model = model
        self.client = httpx.Client(base_url=base_url or "https://api.openai.com/v1", timeout=timeout,
                                   transport=transport, headers={"Authorization": f"Bearer {api_key}"})

    def _body(self, q, passages, history, stream):
        return {"model": self.model, "temperature": 0, "max_tokens": 400, "stream": stream,
                "messages": [{"role": "system", "content": SYSTEM}, *build_messages(q, passages, history)]}

    def generate(self, question, passages, history) -> Generated:
        try:
            r = self.client.post("/chat/completions", json=self._body(question, passages, history, False))
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise ProviderError(f"openai request failed: {e}") from e
        refused = "INSUFFICIENT_CONTEXT" in text
        return Generated("" if refused else text, self.name, sorted({int(n) for n in CITE.findall(text)}), refused)

    def stream(self, question, passages, history) -> Iterator[str]:
        try:
            with self.client.stream("POST", "/chat/completions", json=self._body(question, passages, history, True)) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if line.startswith("data:") and "[DONE]" not in line:
                        delta = json.loads(line[5:])["choices"][0]["delta"].get("content")
                        if delta:
                            yield delta
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise ProviderError(f"openai stream failed: {e}") from e
