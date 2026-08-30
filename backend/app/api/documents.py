from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import Chunk, Document, DocumentVersion, ProcessingLog, User
from ..schemas import DocPatch, SearchIn
from ..security import admin_only, current_user
from ..services import ingestion
from ..services.retrieval import MODES
from ..services.state import get_engine

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _doc_out(d: Document, chunks: int | None = None) -> dict:
    return {"id": d.id, "title": d.title, "category": d.category, "filename": d.source_filename, "status": d.status,
            "error": d.error, "version": d.current_version, "updated_at": d.updated_at, "created_at": d.created_at,
            "chunks": chunks}


def _get(db: Session, did: str) -> Document:
    d = db.get(Document, did)
    if d is None:
        raise HTTPException(404, "Document not found")
    return d


@router.get("")
def list_documents(q: str = "", category: str = "", status: str = "", db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    stmt = select(Document).order_by(Document.title)
    if q:
        stmt = stmt.where(or_(Document.title.ilike(f"%{q}%"), Document.source_filename.ilike(f"%{q}%")))
    if category:
        stmt = stmt.where(Document.category == category)
    if status:
        stmt = stmt.where(Document.status == status)
    counts = dict(db.execute(select(Chunk.document_id, func.count()).where(Chunk.active.is_(True)).group_by(Chunk.document_id)).all())
    return [_doc_out(d, counts.get(d.id, 0)) for d in db.scalars(stmt)]


@router.post("", status_code=202)
async def upload(request: Request, bg: BackgroundTasks, file: UploadFile = File(...), db: Session = Depends(get_db),
                 user: User = Depends(admin_only)):
    data = await file.read(ingestion.get_settings().max_upload_bytes + 1)
    try:
        text, meta, digest = ingestion.prepare(file.filename or "", data)
        doc = ingestion.create_document(db, file.filename, text, meta, digest, user)
    except ingestion.IngestError as e:
        audit(db, user, "document.rejected", file.filename or "", {"reason": str(e)}, request)
        raise HTTPException(e.status, str(e)) from e
    audit(db, user, "document.upload", doc.id, {"title": doc.title}, request)
    bg.add_task(ingestion.process_document, doc.id)
    return _doc_out(doc)


@router.get("/search")
def search_all(q: str = Query(min_length=2, max_length=500), mode: str = "hybrid_rerank", k: int = 5,
               user: User = Depends(current_user)):
    if mode not in MODES:
        raise HTTPException(422, f"mode must be one of {', '.join(MODES)}")
    r = get_engine().search(q, mode=mode, k=min(max(k, 1), 20))
    return {"query": q, "reformulated": r.reformulated, "mode": r.mode, "trace": r.trace, "results": [
        {"chunk_id": p.chunk_id, "document_id": p.document_id, "title": p.title, "section": p.section, "text": p.text,
         "scores": p.scores} for p in r.passages]}


@router.get("/{did}")
def detail(did: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    d = _get(db, did)
    ver = db.scalar(select(DocumentVersion).where(DocumentVersion.document_id == d.id, DocumentVersion.version == d.current_version))
    versions = db.scalars(select(DocumentVersion).where(DocumentVersion.document_id == d.id).order_by(DocumentVersion.version.desc()))
    logs = db.scalars(select(ProcessingLog).where(ProcessingLog.document_id == d.id).order_by(ProcessingLog.at.desc()).limit(30))
    return {**_doc_out(d), "content": ver.content if ver else "",
            "versions": [{"version": v.version, "words": v.word_count, "created_at": v.created_at} for v in versions],
            "logs": [{"at": l.at, "level": l.level, "stage": l.stage, "message": l.message} for l in logs]}


@router.get("/{did}/chunks")
def chunks(did: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _get(db, did)
    rows = db.scalars(select(Chunk).where(Chunk.document_id == did, Chunk.active.is_(True)).order_by(Chunk.ordinal))
    return [{"id": c.id, "ordinal": c.ordinal, "section": c.section, "text": c.text, "words": c.word_count,
             "flagged": c.flagged, "flag_reason": c.flag_reason, "embedding": get_engine().vector_of(c.id)} for c in rows]


@router.patch("/{did}")
def patch(did: str, body: DocPatch, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    d = _get(db, did)
    if body.title is not None:
        d.title = body.title.strip() or d.title
    if body.category is not None:
        d.category = body.category.strip() or d.category
    db.commit()
    audit(db, user, "document.update", d.id, body.model_dump(exclude_none=True), request)
    return _doc_out(d)


@router.post("/{did}/versions", status_code=202)
async def new_version(did: str, request: Request, bg: BackgroundTasks, file: UploadFile = File(...),
                      db: Session = Depends(get_db), user: User = Depends(admin_only)):
    d = _get(db, did)
    data = await file.read(ingestion.get_settings().max_upload_bytes + 1)
    try:
        text, meta, digest = ingestion.prepare(file.filename or "", data)
        ingestion.add_version(db, d, text, meta, digest)
    except ingestion.IngestError as e:
        raise HTTPException(e.status, str(e)) from e
    audit(db, user, "document.version", d.id, {"version": d.current_version}, request)
    bg.add_task(ingestion.process_document, d.id)
    return _doc_out(d)


@router.post("/{did}/reprocess", status_code=202)
def reprocess(did: str, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    d = _get(db, did)
    d.status = "pending"
    db.commit()
    audit(db, user, "document.reprocess", d.id, request=request)
    bg.add_task(ingestion.process_document, d.id)
    return _doc_out(d)


@router.delete("/{did}", status_code=204)
def delete(did: str, request: Request, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    d = _get(db, did)
    audit(db, user, "document.delete", d.id, {"title": d.title}, request)
    ingestion.delete_document(db, d)
