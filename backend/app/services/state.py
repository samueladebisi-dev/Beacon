"""Process-wide singletons (retrieval index, assistant). One process owns the index; see docs/architecture.md."""
from __future__ import annotations

import threading

from ..config import get_settings
from ..db import session_factory
from ..providers import make_provider
from .assistant import Assistant
from .embeddings import make_embedder
from .retrieval import RetrievalEngine

_lock = threading.Lock()
_engine: RetrievalEngine | None = None
_assistant: Assistant | None = None


def reset() -> None:
    global _engine, _assistant
    with _lock:
        _engine = _assistant = None


def get_engine() -> RetrievalEngine:
    global _engine
    with _lock:
        if _engine is None:
            s = get_settings()
            _engine = RetrievalEngine(make_embedder(s.embedding_provider, s.embedding_model, s.embedding_dim), s.data_dir)
            with session_factory()() as db:
                _engine.rebuild(db)
        return _engine


def get_assistant() -> Assistant:
    global _assistant
    eng = get_engine()
    with _lock:
        if _assistant is None:
            s = get_settings()
            _assistant = Assistant(eng, make_provider(s), s)
        return _assistant


def set_provider(provider) -> None:
    """Swap the generator (used by tests and by the admin model switch)."""
    a = get_assistant()
    a.wire(provider)
    a.provider = provider
