"""Create tables, demo users and ingest the sample knowledge base.

    python -m scripts.seed            # idempotent
Demo credentials (development only, printed at the end) come from BEACON_ADMIN_PASSWORD or the documented
demo default; set your own in any shared environment."""
from __future__ import annotations

import sys

from sqlalchemy import select

from app import db as dbmod
from app.config import get_settings
from app.models import Base, Document, User
from app.security import hash_password
from app.services import ingestion, state

DEMO_PASSWORD = "beacon-demo-2026"


def ensure_user(db, email: str, name: str, role: str, password: str) -> User:
    u = db.scalar(select(User).where(User.email == email))
    if u is None:
        u = User(email=email, name=name, role=role, password_hash=hash_password(password))
        db.add(u)
        db.commit()
    return u


def seed(kb: bool = True, users: bool = True) -> dict:
    s = get_settings()
    dbmod.init_engine()
    Base.metadata.create_all(dbmod.engine())
    out = {"users": [], "documents": 0}
    with dbmod.session_factory()() as db:
        if users:
            pw = s.admin_password or DEMO_PASSWORD
            ensure_user(db, s.admin_email, "Demo Admin", "admin", pw)
            ensure_user(db, "agent@beacon.demo", "Demo Agent", "agent", pw)
            out["users"] = [s.admin_email, "agent@beacon.demo"]
            out["password"] = pw
        if kb:
            ids = []
            for path in sorted((s.datasets_dir / "kb").glob("*.md")):
                text, meta, digest = ingestion.prepare(path.name, path.read_bytes())
                if db.scalar(select(Document).where(Document.content_hash == digest)):
                    continue
                doc = ingestion.create_document(db, path.name, text, meta, digest, None)
                ingestion.process_document(doc.id, rebuild=False)
                ids.append(doc.id)
            out["documents"] = len(ids)
        state.reset()
        state.get_engine()
    return out


if __name__ == "__main__":
    r = seed()
    print(f"Seeded {r['documents']} new documents.")
    if r["users"]:
        print("Demo logins (development only):", ", ".join(r["users"]), "/", r["password"])
    sys.exit(0)
