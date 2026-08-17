"""Hybrid retrieval: BM25 + dense vectors (FAISS), reciprocal-rank fusion, feature-based reranking.

Every stage returns scores so the whole pipeline is observable (the `trace` shown in the UI and used by the
evaluation engine) and each stage can be switched off for ablations (`mode`)."""
from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path

import faiss
import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Chunk, Document
from .chunking import ChunkDraft, index_text
from .embeddings import Embedder
from .textutil import tokens

log = logging.getLogger("beacon.retrieval")
MODES = ("bm25", "dense", "hybrid", "hybrid_rerank")
PRONOUNS = {"it", "that", "this", "those", "them", "they", "there", "one"}


@dataclass
class Passage:
    chunk_id: str
    document_id: str
    title: str
    section: str
    text: str
    ordinal: int
    scores: dict = field(default_factory=dict)
    score: float = 0.0  # final ranking score in [0, 1] for hybrid_rerank


@dataclass
class Retrieval:
    query: str
    reformulated: str
    mode: str
    passages: list[Passage]
    trace: dict


def reformulate(query: str, history: list[str]) -> str:
    """Conversation-aware rewrite: a short or pronoun-led follow-up borrows the content words of the previous
    user question ("what about yearly?" after "How much is Pro?")."""
    q = " ".join(query.split())
    if not history:
        return q
    words = q.lower().replace("?", "").split()
    follow_up = len(tokens(q)) < 3 or (words and words[0] in PRONOUNS) or q.lower().startswith(("what about", "and ", "how about"))
    if not follow_up:
        return q
    prev = history[-1]
    return f"{q} ({' '.join(tokens(prev)[:8])})"


class RetrievalEngine:
    def __init__(self, embedder: Embedder, data_dir: Path):
        self.embedder = embedder
        self.data_dir = data_dir
        self.lock = threading.RLock()
        self.passages: list[Passage] = []
        self._texts: list[str] = []
        self._tok: list[list[str]] = []
        self._head_tok: list[set[str]] = []
        self.bm25: BM25Okapi | None = None
        self._idf: dict[str, float] = {}
        self._idf_max = 1.0
        self.index: faiss.Index | None = None
        self.built_at: str | None = None

    # ---- build -----------------------------------------------------------------------------------
    def rebuild(self, db: Session) -> dict:
        import datetime as dt
        rows = db.execute(
            select(Chunk, Document.title).join(Document, Document.id == Chunk.document_id)
            .where(Chunk.active.is_(True), Chunk.flagged.is_(False), Document.status == "ready")
            .order_by(Document.title, Chunk.ordinal)).all()
        passages, texts = [], []
        for c, title in rows:
            passages.append(Passage(c.id, c.document_id, title, c.section, c.text, c.ordinal))
            texts.append(index_text(title, ChunkDraft(c.section, c.text, 0, 0)))
        with self.lock:
            self.passages, self._texts = passages, texts
            self._tok = [tokens(t) for t in texts]
            self._head_tok = [set(tokens(p.title + " " + p.section)) for p in passages]
            self.bm25 = BM25Okapi(self._tok) if passages else None
            if self.bm25:
                self._idf = {t: max(v, 0.1) for t, v in self.bm25.idf.items()}
                self._idf_max = max(self._idf.values())
            if passages:
                if self.embedder.needs_fit:
                    self.embedder.fit(texts)
                vecs = self.embedder.embed(texts)
                self.index = faiss.IndexFlatIP(vecs.shape[1])
                self.index.add(vecs)
                self._persist()
            else:
                self.index = None
            self.built_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        info = self.status()
        log.info("index rebuilt", extra={"ctx": info})
        return info

    def _persist(self) -> None:
        try:
            faiss.write_index(self.index, str(self.data_dir / "vectors.faiss"))
            (self.data_dir / "vectors.meta.json").write_text(json.dumps(
                {"chunk_ids": [p.chunk_id for p in self.passages], **self.embedder.describe()}))
        except OSError as e:  # persistence is a cache; the index is rebuilt from the database on start
            log.warning("could not persist vector index: %s", e)

    def term_weight(self, term: str) -> float:
        """Rarity weight of a (stemmed) term; a term the corpus has never seen is the rarest of all, which is what
        makes 'Salesforce' or 'Apple Pay' count against an answer."""
        return self._idf.get(term, self._idf_max)

    def status(self) -> dict:
        return {"chunks": len(self.passages), "documents": len({p.document_id for p in self.passages}),
                "vector_index": "faiss.IndexFlatIP", "vectors": int(self.index.ntotal) if self.index else 0,
                "embedder": self.embedder.describe(), "built_at": self.built_at}

    def vector_of(self, chunk_id: str) -> dict | None:
        with self.lock:
            for i, p in enumerate(self.passages):
                if p.chunk_id == chunk_id and self.index is not None:
                    v = self.index.reconstruct(i)
                    return {"dim": len(v), "norm": round(float(np.linalg.norm(v)), 4),
                            "head": [round(float(x), 4) for x in v[:12]]}
        return None

    # ---- search ----------------------------------------------------------------------------------
    def search(self, query: str, mode: str = "hybrid_rerank", k: int = 4, candidates: int = 20,
               history: list[str] | None = None) -> Retrieval:
        if mode not in MODES:
            raise ValueError(f"unknown retrieval mode {mode!r}")
        rq = reformulate(query, history or [])
        with self.lock:
            if not self.passages or self.bm25 is None or self.index is None:
                return Retrieval(query, rq, mode, [], {"stages": {}, "empty_index": True})
            qt = tokens(rq)
            n = len(self.passages)
            bm = np.asarray(self.bm25.get_scores(qt)) if qt else np.zeros(n)
            qv = self.embedder.embed([rq])
            sims, ids = self.index.search(qv, min(candidates, n))
            dense = {int(i): float(s) for i, s in zip(ids[0], sims[0]) if i >= 0}
            bm_rank = [int(i) for i in np.argsort(-bm)[:candidates] if bm[i] > 0]
            de_rank = [int(i) for i in sorted(dense, key=dense.get, reverse=True)]
            bmax = float(bm.max()) if bm.size and bm.max() > 0 else 1.0

            if mode == "bm25":
                order = bm_rank
            elif mode == "dense":
                order = de_rank
            else:
                rrf: dict[int, float] = {}
                for rank_list in (bm_rank, de_rank):
                    for r, i in enumerate(rank_list):
                        rrf[i] = rrf.get(i, 0.0) + 1.0 / (60 + r + 1)
                order = sorted(rrf, key=rrf.get, reverse=True)
            fused = order[:candidates]
            out: list[Passage] = []
            qset = set(qt)
            wtotal = sum(self.term_weight(t) for t in qset) or 1.0
            qbi = set(zip(qt, qt[1:]))
            for i in fused:
                p = self.passages[i]
                cov = len(qset & set(self._tok[i])) / len(qset) if qset else 0.0
                head = len(qset & self._head_tok[i]) / len(qset) if qset else 0.0
                bi = len(qbi & set(zip(self._tok[i], self._tok[i][1:]))) / len(qbi) if qbi else 0.0
                bmn = float(bm[i]) / bmax
                dn = max(0.0, dense.get(i, float(self.index.reconstruct(i) @ qv[0])))
                wcov = sum(self.term_weight(t) for t in qset & set(self._tok[i])) / wtotal
                rerank = 0.25 * cov + 0.25 * wcov + 0.15 * bmn + 0.15 * dn + 0.10 * head + 0.10 * bi
                p2 = Passage(p.chunk_id, p.document_id, p.title, p.section, p.text, p.ordinal,
                             {"bm25": round(float(bm[i]), 4), "dense": round(dn, 4), "coverage": round(cov, 4), "weighted_coverage": round(wcov, 4),
                              "heading": round(head, 4), "bigram": round(bi, 4), "rerank": round(rerank, 4)})
                p2.score = rerank if mode == "hybrid_rerank" else (bmn if mode == "bm25" else dn if mode == "dense" else cov)
                out.append(p2)
            if mode == "hybrid_rerank":
                out.sort(key=lambda p: p.score, reverse=True)
            trace = {"stages": {"bm25_candidates": len(bm_rank), "dense_candidates": len(de_rank), "fused": len(fused)},
                     "query_terms": qt, "mode": mode}
            return Retrieval(query, rq, mode, out[: max(k, 1)], trace)


def top_documents(passages: list[Passage]) -> list[str]:
    """Document ids in rank order (first appearance), the unit the retrieval metrics are computed on."""
    seen, out = set(), []
    for p in passages:
        if p.document_id not in seen:
            seen.add(p.document_id)
            out.append(p.document_id)
    return out
