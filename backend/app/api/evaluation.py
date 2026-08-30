from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import EvalResult, EvalRun, User
from ..schemas import EvalIn
from ..security import admin_only, current_user
from ..services.evaluation import start_run
from ..services.retrieval import MODES

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


def _run(r: EvalRun) -> dict:
    return {"id": r.id, "name": r.name, "status": r.status, "dataset": r.dataset, "dataset_sha256": r.dataset_sha256,
            "config": r.config, "summary": r.summary, "error": r.error, "started_at": r.started_at, "finished_at": r.finished_at}


@router.get("/runs")
def runs(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return [_run(r) for r in db.scalars(select(EvalRun).order_by(EvalRun.started_at.desc()).limit(50))]


@router.post("/runs", status_code=202)
def create(body: EvalIn, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    if body.mode not in MODES:
        raise HTTPException(422, f"mode must be one of {', '.join(MODES)}")
    run = start_run(db, body.name, body.mode, body.k)
    audit(db, user, "evaluation.start", run.id, body.model_dump(), request)
    return _run(run)


def _get(db: Session, rid: str) -> EvalRun:
    r = db.get(EvalRun, rid)
    if r is None:
        raise HTTPException(404, "Run not found")
    return r


@router.get("/runs/{rid}")
def run(rid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _run(_get(db, rid))


@router.get("/runs/{rid}/results")
def results(rid: str, failed_only: bool = False, category: str = "", split: str = "", db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    _get(db, rid)
    q = select(EvalResult).where(EvalResult.run_id == rid)
    if category:
        q = q.where(EvalResult.category == category)
    if split:
        q = q.where(EvalResult.split == split)
    rows = [r for r in db.scalars(q) if not (failed_only and r.data.get("correct"))]
    return [{"case_id": r.case_id, "category": r.category, "split": r.split, **r.data} for r in sorted(rows, key=lambda r: r.case_id)]


@router.get("/compare")
def compare(a: str, b: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    ra, rb = _get(db, a), _get(db, b)
    ca = {r.case_id: r.data.get("correct") for r in db.scalars(select(EvalResult).where(EvalResult.run_id == a))}
    cb = {r.case_id: r.data.get("correct") for r in db.scalars(select(EvalResult).where(EvalResult.run_id == b))}
    return {"a": _run(ra), "b": _run(rb), "fixed": sorted(k for k in ca if not ca[k] and cb.get(k)),
            "regressed": sorted(k for k in ca if ca[k] and not cb.get(k, True))}


@router.delete("/runs/{rid}", status_code=204)
def delete(rid: str, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    r = _get(db, rid)
    audit(db, user, "evaluation.delete", r.id, request=request)
    db.delete(r)
    db.commit()
