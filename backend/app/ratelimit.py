"""Sliding-window rate limiter, per client key and bucket (in-process; see docs/deployment.md for the Redis note)."""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import get_settings

_hits: dict[tuple[str, str], deque] = defaultdict(deque)
_lock = threading.Lock()


def reset() -> None:
    with _lock:
        _hits.clear()


def limiter(bucket: str):
    def dep(request: Request) -> None:
        s = get_settings()
        limit = {"chat": s.rate_chat, "login": s.rate_login}.get(bucket, s.rate_default)
        key = (request.client.host if request.client else "?", bucket)
        t = time.monotonic()
        with _lock:
            q = _hits[key]
            while q and t - q[0] > s.rate_window_s:
                q.popleft()
            if len(q) >= limit:
                wait = int(s.rate_window_s - (t - q[0])) + 1
                raise HTTPException(429, f"Too many requests. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})
            q.append(t)
    return dep
