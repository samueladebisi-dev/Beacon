from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import get_settings


class Base(DeclarativeBase):
    pass


_engine = None
_Session = None


def init_engine(url: str | None = None):
    """(Re)create the engine; tests call this with an in-memory URL."""
    global _engine, _Session
    url = url or get_settings().database_url
    kw: dict = {}
    if url.startswith("sqlite"):
        kw["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            kw["poolclass"] = StaticPool
    _engine = create_engine(url, future=True, **kw)
    if url.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _fk(dbapi, _):  # noqa: ANN001
            dbapi.execute("PRAGMA foreign_keys=ON")
    _Session = sessionmaker(_engine, expire_on_commit=False, future=True)
    return _engine


def engine():
    return _engine or init_engine()


def session_factory():
    engine()
    return _Session


def get_db() -> Iterator[Session]:
    db = session_factory()()
    try:
        yield db
    finally:
        db.close()
