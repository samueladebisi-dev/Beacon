import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Document, EvalRun, Message, User, now
from ..security import current_user

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def overview(days: int = 14, db: Session = Depends(get_db), user: User = Depends(current_user)):
    days = min(max(days, 1), 90)
    since = now() - dt.timedelta(days=days)
    msgs = list(db.scalars(select(Message).where(Message.role == "assistant", Message.created_at >= since)))
    answered = [m for m in msgs if m.answerable]
    by_day: dict[str, dict] = {}
    for i in range(days):
        d = (now() - dt.timedelta(days=days - 1 - i)).date().isoformat()
        by_day[d] = {"date": d, "questions": 0, "answered": 0, "refused": 0}
    for m in msgs:
        row = by_day.get(m.created_at.date().isoformat())
        if row:
            row["questions"] += 1
            row["answered" if m.answerable else "refused"] += 1
    rated = [m.feedback for m in msgs if m.feedback]
    cites: dict[str, int] = {}
    for m in answered:
        for s in m.sources or []:
            cites[s["title"]] = cites.get(s["title"], 0) + 1
    lat = sorted(m.latency_ms for m in msgs if m.latency_ms is not None)
    last = db.scalar(select(EvalRun).where(EvalRun.status == "done").order_by(EvalRun.finished_at.desc()))
    return {
        "window_days": days, "questions": len(msgs), "answered": len(answered), "refused": len(msgs) - len(answered),
        "answer_rate": round(len(answered) / len(msgs), 3) if msgs else None,
        "avg_confidence": round(sum(m.confidence or 0 for m in answered) / len(answered), 3) if answered else None,
        "latency_ms": {"p50": lat[len(lat) // 2] if lat else None, "p95": lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else None},
        "helpful": sum(1 for f in rated if f == 1), "not_helpful": sum(1 for f in rated if f == -1),
        "by_day": list(by_day.values()), "top_documents": sorted(({"title": k, "citations": v} for k, v in cites.items()),
                                                                key=lambda r: -r["citations"])[:8],
        "documents": db.scalar(select(func.count()).select_from(Document)),
        "latest_evaluation": ({"id": last.id, "name": last.name, "mode": last.config.get("mode"),
                               "test_accuracy": last.summary.get("test_split", {}).get("accuracy"),
                               "finished_at": last.finished_at} if last else None),
        "unanswered_questions": _unanswered(db),
    }


def _unanswered(db: Session) -> list[dict]:
    """The questions the assistant refused most recently: gaps in the documentation."""
    rows = db.execute(select(Message).where(Message.role == "assistant", Message.answerable.is_(False))
                      .order_by(Message.created_at.desc()).limit(8)).scalars().all()
    out = []
    for m in rows:
        q = db.scalar(select(Message.content).where(Message.conversation_id == m.conversation_id, Message.role == "user",
                                                    Message.created_at <= m.created_at).order_by(Message.created_at.desc()))
        out.append({"question": q, "at": m.created_at, "confidence": m.confidence})
    return out
