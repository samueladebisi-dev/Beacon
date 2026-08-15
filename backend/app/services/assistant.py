"""The answering pipeline: reformulate -> retrieve -> rerank -> confidence gate -> generate -> verify -> cite."""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field

from ..config import Settings
from ..providers import ProviderError
from ..providers.base import GenPassage, Generated, Provider
from ..providers.extractive import ExtractiveProvider, passage_sentences
from .grounding import grounding, strip_cites
from .retrieval import Passage, RetrievalEngine
from .textutil import tokens

log = logging.getLogger("beacon.assistant")
CITE = re.compile(r"\[(\d+)\]")
REFUSAL = ("I couldn't find this in our help documentation, so I'd rather not guess. "
           "Please contact support so a person can help.")


@dataclass
class AnswerResult:
    question: str
    answer: str
    answerable: bool
    confidence: float
    sources: list[dict]
    related: list[dict] = field(default_factory=list)
    trace: dict = field(default_factory=dict)
    latency_ms: float = 0.0
    degraded: bool = False

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _jacc(a: str, b: str) -> float:
    x, y = set(tokens(a)), set(tokens(b))
    return len(x & y) / len(x | y) if x | y else 0.0


class Assistant:
    def __init__(self, engine: RetrievalEngine, provider: Provider, settings: Settings):
        self.engine, self.provider, self.s = engine, provider, settings
        self._fallback = ExtractiveProvider()
        self.wire(self._fallback)
        self.wire(provider)

    def wire(self, provider) -> None:
        """Give the extractive generator the index's rarity weights and embedder."""
        if isinstance(provider, ExtractiveProvider):
            provider.weight = self.engine.term_weight
            provider.embed = self.engine.embedder.embed

    # -- helpers -----------------------------------------------------------------------------------
    @staticmethod
    def confidence(passages: list[Passage]) -> float:
        return float(passages[0].scores.get("rerank", 0.0)) if passages else 0.0

    def _gen_passages(self, passages: list[Passage]) -> list[GenPassage]:
        top = passages[0].scores.get("rerank", 0.0)
        keep = [p for p in passages if p.scores.get("rerank", 0.0) >= 0.6 * top][:3]
        return [GenPassage(i + 1, p.title, p.section, p.text, p.scores.get("rerank", 0.0)) for i, p in enumerate(keep)]

    def _sources(self, gens: list[GenPassage], passages: list[Passage], answer: str) -> list[dict]:
        cited = {int(n) for n in CITE.findall(answer)} or {g.n for g in gens}
        out = []
        for g, p in zip(gens, passages):
            if g.n not in cited:
                continue
            sents = [s for s in re.split(r"(?<=[.!?])\s+", strip_cites(answer)) if s]
            sup = [x for x in passage_sentences(p.text) if any(_jacc(x, s) >= 0.45 for s in sents)]
            out.append({"n": g.n, "document_id": p.document_id, "chunk_id": p.chunk_id, "title": p.title,
                        "section": p.section, "score": round(g.score, 4), "passage": p.text,
                        "supporting": sup or passage_sentences(p.text)[:1], "scores": p.scores})
        return out

    # -- main --------------------------------------------------------------------------------------
    def answer(self, question: str, history: list[tuple[str, str]] | None = None, mode: str = "hybrid_rerank",
               k: int | None = None) -> AnswerResult:
        t0 = time.perf_counter()
        history = history or []
        user_hist = [c for r, c in history if r == "user"]
        r = self.engine.search(question, mode=mode, k=k or self.s.top_k, candidates=self.s.candidate_k, history=user_hist)
        conf = self.confidence(r.passages)
        trace = {"reformulated": r.reformulated, "mode": r.mode, **r.trace,
                 "candidates": [{"title": p.title, "section": p.section, "scores": p.scores} for p in r.passages],
                 "threshold": self.s.min_confidence, "provider": self.provider.name}
        related = [{"document_id": p.document_id, "title": p.title, "section": p.section}
                   for p in r.passages[:2]]
        if not r.passages or conf < self.s.min_confidence:
            trace["decision"] = "refused: best passage below the confidence threshold"
            return self._done(AnswerResult(question, REFUSAL, False, conf, [], related, trace), t0)
        gens = self._gen_passages(r.passages)
        degraded = False
        try:
            g: Generated = self.provider.generate(question, gens, history)
        except ProviderError as e:
            log.warning("provider failed, using extractive fallback: %s", e)
            g, degraded = self._fallback.generate(question, gens, history), True
            trace["provider_error"] = str(e)[:200]
        if g.refused or not g.text.strip():
            trace["decision"] = "refused: generator found no supporting sentence"
            return self._done(AnswerResult(question, REFUSAL, False, conf, [], related, trace, degraded=degraded), t0)
        gr = grounding(g.text, [p.text for p in gens])
        if self.provider.name != "extractive" and gr["faithfulness"] < self.s.faithfulness_floor:
            trace["hallucination_guard"] = {"replaced": True, "unsupported": gr["unsupported"][:3]}
            g, degraded = self._fallback.generate(question, gens, history), True
            gr = grounding(g.text, [p.text for p in gens])
        trace["grounding"] = gr
        trace["decision"] = "answered"
        return self._done(AnswerResult(question, g.text, True, conf, self._sources(gens, r.passages, g.text), related,
                                       trace, degraded=degraded), t0)

    @staticmethod
    def _done(res: AnswerResult, t0: float) -> AnswerResult:
        res.latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return res
