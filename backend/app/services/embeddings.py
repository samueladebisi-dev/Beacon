"""Embedding providers behind one interface.

local                 TF-IDF (word 1-2 grams) + truncated SVD (latent semantic analysis), fitted on the indexed corpus.
                      No download, deterministic, runs anywhere. Semantic only to the degree the corpus supports it.
sentence-transformers A pretrained model (default BAAI/bge-small-en-v1.5); needs the model to be downloadable.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import numpy as np

from .textutil import tokens

log = logging.getLogger("beacon.embeddings")


class Embedder(ABC):
    name: str
    needs_fit: bool = False
    dim: int = 0

    def fit(self, texts: list[str]) -> None:  # noqa: B027
        pass

    @abstractmethod
    def embed(self, texts: list[str]) -> np.ndarray:
        """L2-normalised float32 matrix (n, dim)."""

    def describe(self) -> dict:
        return {"provider": self.name, "dim": self.dim}


def _l2(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1
    return (m / n).astype(np.float32)


class LocalLsaEmbedder(Embedder):
    name = "local-tfidf-lsa"
    needs_fit = True

    def __init__(self, dim: int = 128):
        self.target_dim = dim
        self.vec = None
        self.svd = None

    def fit(self, texts: list[str]) -> None:
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vec = TfidfVectorizer(tokenizer=tokens, token_pattern=None, lowercase=False, ngram_range=(1, 2),
                                   sublinear_tf=True, min_df=1)
        x = self.vec.fit_transform(texts)
        comps = max(1, min(self.target_dim, x.shape[0] - 1, x.shape[1] - 1))
        self.svd = TruncatedSVD(n_components=comps, random_state=13)
        self.svd.fit(x)
        self.dim = comps
        log.info("fitted local embedder", extra={"ctx": {"docs": x.shape[0], "vocab": x.shape[1], "dim": comps}})

    def embed(self, texts: list[str]) -> np.ndarray:
        if self.vec is None:
            raise RuntimeError("embedder is not fitted: index some documents first")
        return _l2(self.svd.transform(self.vec.transform(texts)))

    def describe(self) -> dict:
        return {"provider": self.name, "dim": self.dim, "vocabulary": len(self.vec.vocabulary_) if self.vec else 0,
                "explained_variance": round(float(self.svd.explained_variance_ratio_.sum()), 4) if self.svd else None}


class SentenceTransformerEmbedder(Embedder):
    name = "sentence-transformers"

    def __init__(self, model: str):
        self.model_name = model
        self._m = None

    def _load(self):
        if self._m is None:
            from sentence_transformers import SentenceTransformer  # optional dependency
            self._m = SentenceTransformer(self.model_name)
            self.dim = self._m.get_sentence_embedding_dimension()
        return self._m

    def embed(self, texts: list[str]) -> np.ndarray:
        return _l2(np.asarray(self._load().encode(texts, normalize_embeddings=True)))

    def describe(self) -> dict:
        return {"provider": self.name, "model": self.model_name, "dim": self.dim}


def make_embedder(provider: str, model: str, dim: int) -> Embedder:
    if provider == "local":
        return LocalLsaEmbedder(dim)
    if provider == "sentence-transformers":
        return SentenceTransformerEmbedder(model)
    raise ValueError(f"unknown embedding provider {provider!r}")
