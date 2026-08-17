"""Document ingestion: validate -> extract -> clean -> version -> (background) chunk, screen, index."""
from __future__ import annotations

import hashlib
import logging
import re

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import session_factory
from ..models import Chunk, Document, DocumentVersion, ProcessingLog, User
from .chunking import chunk_markdown
from .cleaning import clean_text
from .extraction import ExtractionError, extract_text, sniff
from .guard import scan

log = logging.getLogger("beacon.ingestion")


class IngestError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def plog(db: Session, document_id: str | None, stage: str, message: str, level: str = "info") -> None:
    db.add(ProcessingLog(document_id=document_id, stage=stage, message=message, level=level))
    db.flush()


def _title_from(text: str, meta: dict, filename: str) -> str:
    if meta.get("title"):
        return meta["title"][:255]
    m = re.search(r"^#\s+(.+)$", text, re.M)
    if m:
        return m.group(1).strip()[:255]
    return re.sub(r"[-_]+", " ", filename.rsplit(".", 1)[0]).strip().title()[:255] or "Untitled"


def prepare(filename: str, data: bytes) -> tuple[str, dict, str]:
    """Validate and extract. Returns (clean text, metadata, sha256). Raises IngestError."""
    s = get_settings()
    if not data:
        raise IngestError("The uploaded file is empty")
    if len(data) > s.max_upload_bytes:
        raise IngestError(f"File is larger than {s.max_upload_bytes // (1024 * 1024)} MB", 413)
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in s.allowed_extensions:
        raise IngestError(f"Unsupported file type {ext or '(none)'}; allowed: {', '.join(s.allowed_extensions)}", 415)
    try:
        kind = sniff(filename, data)
        text, meta = extract_text(kind, data)
    except ExtractionError as e:
        raise IngestError(str(e)) from e
    text = clean_text(text)
    if len(text.split()) < 5:
        raise IngestError("The document contains no readable text")
    return text, meta, hashlib.sha256(text.encode()).hexdigest()


def create_document(db: Session, filename: str, text: str, meta: dict, digest: str, user: User | None,
                    title: str | None = None, category: str | None = None) -> Document:
    dup = db.scalar(select(Document).where(Document.content_hash == digest))
    if dup:
        raise IngestError(f"Duplicate of existing document '{dup.title}'", 409)
    doc = Document(title=(title or _title_from(text, meta, filename)), category=category or meta.get("category", "General"),
                   source_filename=filename[:255], status="pending", content_hash=digest,
                   created_by=user.id if user else None, current_version=1)
    db.add(doc)
    db.flush()
    db.add(DocumentVersion(document_id=doc.id, version=1, content=text, content_hash=digest,
                           word_count=len(text.split()), meta=meta))
    plog(db, doc.id, "upload", f"Accepted {filename} ({len(text.split())} words)")
    db.commit()
    return doc


def add_version(db: Session, doc: Document, text: str, meta: dict, digest: str) -> Document:
    if digest == doc.content_hash:
        raise IngestError("The new content is identical to the current version", 409)
    other = db.scalar(select(Document).where(Document.content_hash == digest, Document.id != doc.id))
    if other:
        raise IngestError(f"Duplicate of existing document '{other.title}'", 409)
    doc.current_version += 1
    doc.content_hash, doc.status, doc.error = digest, "pending", ""
    db.add(DocumentVersion(document_id=doc.id, version=doc.current_version, content=text, content_hash=digest,
                           word_count=len(text.split()), meta=meta))
    plog(db, doc.id, "upload", f"New version {doc.current_version} accepted")
    db.commit()
    return doc


def process_document(document_id: str, rebuild: bool = True) -> None:
    """Chunk and screen the current version, activate its chunks, then rebuild the search index.
    Runs in a background task with its own session; failures are recorded on the document."""
    from . import state
    s = get_settings()
    db = session_factory()()
    try:
        doc = db.get(Document, document_id)
        if doc is None:
            return
        doc.status = "processing"
        db.commit()
        ver = db.scalar(select(DocumentVersion).where(DocumentVersion.document_id == doc.id,
                                                      DocumentVersion.version == doc.current_version))
        db.execute(update(Chunk).where(Chunk.document_id == doc.id).values(active=False))
        drafts = chunk_markdown(ver.content, s.chunk_target_words)
        flagged = 0
        for i, d in enumerate(drafts):
            why = scan(d.text)
            flagged += bool(why)
            db.add(Chunk(version_id=ver.id, document_id=doc.id, ordinal=i, section=d.section[:255], text=d.text,
                         word_count=d.words, start_char=d.start, end_char=d.end, flagged=bool(why),
                         flag_reason=why or "", active=True))
        plog(db, doc.id, "chunk", f"Created {len(drafts)} chunks" + (f", quarantined {flagged} suspected prompt injection" if flagged else ""),
             "warn" if flagged else "info")
        doc.status = "ready"
        db.commit()
        if rebuild:
            info = state.get_engine().rebuild(db)
            plog(db, doc.id, "index", f"Index rebuilt: {info['vectors']} vectors")
            db.commit()
    except Exception as e:  # noqa: BLE001 - recorded, never raised into the worker
        log.exception("ingestion failed")
        db.rollback()
        doc = db.get(Document, document_id)
        if doc:
            doc.status, doc.error = "failed", str(e)[:500]
            plog(db, document_id, "error", str(e)[:500], "error")
            db.commit()
    finally:
        db.close()


def delete_document(db: Session, doc: Document) -> None:
    from . import state
    db.delete(doc)
    db.commit()
    state.get_engine().rebuild(db)
