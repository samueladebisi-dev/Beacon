"""Anthropic Messages API over httpx (no SDK dependency). Configure BEACON_LLM_PROVIDER=anthropic,
BEACON_LLM_API_KEY and BEACON_LLM_MODEL."""
from __future__ import annotations

import json
import re
from collections.abc import Iterator

import httpx

from .base import GenPassage, Generated, Provider, ProviderError
from .prompt import SYSTEM, build_messages

CITE = re.compile(r"\[(\d+)\]")


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str, base_url: str = "", timeout: float = 30.0,
                 transport: httpx.BaseTransport | None = None):
        if not api_key or not model:
            raise ProviderError("anthropic provider needs BEACON_LLM_API_KEY and BEACON_LLM_MODEL")
        self.model = model
        self.client = httpx.Client(base_url=base_url or "https://api.anthropic.com", timeout=timeout, transport=transport,
                                   headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"})

    def _body(self, q, passages, history, stream):
        return {"model": self.model, "max_tokens": 400, "temperature": 0, "system": SYSTEM, "stream": stream,
                "messages": build_messages(q, passages, history)}

    def generate(self, question, passages, history) -> Generated:
        try:
            r = self.client.post("/v1/messages", json=self._body(question, passages, history, False))
            r.raise_for_status()
            text = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text").strip()
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise ProviderError(f"anthropic request failed: {e}") from e
        refused = "INSUFFICIENT_CONTEXT" in text
        return Generated("" if refused else text, self.name, sorted({int(n) for n in CITE.findall(text)}), refused)

    def stream(self, question, passages, history) -> Iterator[str]:
        try:
            with self.client.stream("POST", "/v1/messages", json=self._body(question, passages, history, True)) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if line.startswith("data:"):
                        ev = json.loads(line[5:])
                        if ev.get("type") == "content_block_delta" and ev["delta"].get("type") == "text_delta":
                            yield ev["delta"]["text"]
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise ProviderError(f"anthropic stream failed: {e}") from e
