from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field


class ProviderError(RuntimeError):
    """The LLM provider failed (network, auth, rate limit, malformed response)."""


@dataclass
class GenPassage:
    n: int  # citation number shown to the user, starting at 1
    title: str
    section: str
    text: str
    score: float = 0.0


@dataclass
class Generated:
    text: str
    provider: str
    cited: list[int] = field(default_factory=list)
    refused: bool = False


class Provider(ABC):
    name: str

    @abstractmethod
    def generate(self, question: str, passages: list[GenPassage], history: list[tuple[str, str]]) -> Generated: ...

    def stream(self, question: str, passages: list[GenPassage], history: list[tuple[str, str]]) -> Iterator[str]:
        yield self.generate(question, passages, history).text
