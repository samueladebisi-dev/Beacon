"""OPTIONAL demo data: replays benchmark questions through the real pipeline and back-dates the conversations over the
last 14 days so the dashboard has something to chart. The answers, confidences and latencies are real pipeline output;
only the timestamps and the (random) helpful/not-helpful ratings are synthetic. Conversations are flagged is_demo.

    python -m scripts.seed_demo_traffic        # add
    python -m scripts.seed_demo_traffic --clear
"""
import argparse
import datetime as dt
import json
import random

from sqlalchemy import delete, select

from app import db as dbmod
from app.config import get_settings
from app.models import Conversation, Message, User, now
from app.services.state import get_assistant


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clear", action="store_true")
    ap.add_argument("--n", type=int, default=60)
    a = ap.parse_args()
    dbmod.init_engine()
    with dbmod.session_factory()() as db:
        db.execute(delete(Conversation).where(Conversation.is_demo.is_(True)))
        db.commit()
        if a.clear:
            return
        rng = random.Random(7)
        agent = db.scalar(select(User).where(User.email == "agent@beacon.demo"))
        path = get_settings().datasets_dir / "benchmark" / "benchmark-v1.jsonl"
        qs = [json.loads(l)["question"] for l in path.read_text().splitlines() if l.strip()]
        assistant = get_assistant()
        for q in rng.sample(qs, min(a.n, len(qs))):
            res = assistant.answer(q, [])
            when = now() - dt.timedelta(days=rng.random() * 14, hours=rng.random() * 8)
            c = Conversation(user_id=agent.id if agent else None, title=q[:60], is_demo=True, created_at=when)
            db.add(c)
            db.flush()
            db.add(Message(conversation_id=c.id, role="user", content=q, created_at=when))
            db.add(Message(conversation_id=c.id, role="assistant", content=res.answer, answerable=res.answerable,
                           confidence=res.confidence, latency_ms=res.latency_ms, sources=res.sources, trace=res.trace,
                           feedback=rng.choice([1, 1, 1, -1, None, None]) if res.answerable else None,
                           created_at=when + dt.timedelta(seconds=2)))
        db.commit()
        print(f"added {a.n} demo conversations (is_demo=true)")


if __name__ == "__main__":
    main()
