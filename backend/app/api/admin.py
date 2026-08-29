import platform
import time

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..models import AuditLog, Chunk, Document, ErrorLog, ProcessingLog, User
from ..security import admin_only
from ..services.state import get_assistant, get_engine

router = APIRouter(prefix="/api/admin", tags=["admin"])
STARTED = time.time()


@router.get("/health")
def health(db: Session = Depends(get_db), user: User = Depends(admin_only)):
    s = get_settings()
    try:
        db.execute(text("select 1"))
        dbs = "ok"
    except Exception as e:  # noqa: BLE001
        dbs = f"error: {e}"
    return {"database": dbs, "index": get_engine().status(), "provider": get_assistant().provider.name,
            "uptime_s": int(time.time() - STARTED), "env": s.env, "python": platform.python_version(),
            "pending_documents": db.scalar(select(func.count()).select_from(Document).where(Document.status.in_(["pending", "processing"]))),
            "failed_documents": db.scalar(select(func.count()).select_from(Document).where(Document.status == "failed")),
            "quarantined_chunks": db.scalar(select(func.count()).select_from(Chunk).where(Chunk.flagged.is_(True), Chunk.active.is_(True)))}


@router.get("/config")
def config(user: User = Depends(admin_only)):
    s = get_settings()
    return {"embedding_provider": s.embedding_provider, "embedding_dim": s.embedding_dim, "top_k": s.top_k,
            "candidate_k": s.candidate_k, "min_confidence": s.min_confidence, "chunk_target_words": s.chunk_target_words,
            "llm_provider": s.llm_provider, "llm_model": s.llm_model or None, "llm_key_set": bool(s.llm_api_key),
            "max_upload_mb": s.max_upload_bytes // (1024 * 1024), "allowed_extensions": s.allowed_extensions,
            "rate_limits_per_window": {"window_s": s.rate_window_s, "chat": s.rate_chat, "login": s.rate_login, "default": s.rate_default}}


@router.post("/reindex")
def reindex(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    info = get_engine().rebuild(db)
    audit(db, user, "index.rebuild", detail=info, request=request)
    return info


@router.get("/logs/{kind}")
def logs(kind: str, limit: int = 100, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    limit = min(max(limit, 1), 500)
    if kind == "audit":
        rows = db.scalars(select(AuditLog).order_by(AuditLog.at.desc()).limit(limit))
        return [{"at": r.at, "actor": r.actor, "action": r.action, "target": r.target, "detail": r.detail, "ip": r.ip} for r in rows]
    if kind == "processing":
        rows = db.scalars(select(ProcessingLog).order_by(ProcessingLog.at.desc()).limit(limit))
        return [{"at": r.at, "document_id": r.document_id, "level": r.level, "stage": r.stage, "message": r.message} for r in rows]
    if kind == "errors":
        rows = db.scalars(select(ErrorLog).order_by(ErrorLog.at.desc()).limit(limit))
        return [{"at": r.at, "request_id": r.request_id, "path": r.path, "status": r.status, "message": r.message} for r in rows]
    from fastapi import HTTPException
    raise HTTPException(404, "kind must be audit, processing or errors")


@router.get("/users")
def users(db: Session = Depends(get_db), user: User = Depends(admin_only)):
    return [{"id": u.id, "email": u.email, "name": u.name, "role": u.role, "active": u.is_active}
            for u in db.scalars(select(User).order_by(User.email))]
