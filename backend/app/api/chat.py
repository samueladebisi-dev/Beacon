import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Conversation, Message, User
from ..ratelimit import limiter
from ..schemas import AskIn, FeedbackIn
from ..security import current_user
from ..services.retrieval import MODES
from ..services.state import get_assistant

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _conv(db: Session, user: User, cid: str | None, first_q: str) -> Conversation:
    if cid:
        c = db.get(Conversation, cid)
        if c is None or (c.user_id != user.id and user.role != "admin"):
            raise HTTPException(404, "Conversation not found")
        return c
    c = Conversation(user_id=user.id, title=first_q[:60])
    db.add(c)
    db.flush()
    return c


def _ask(db: Session, user: User, body: AskIn):
    if body.mode not in MODES:
        raise HTTPException(422, f"mode must be one of {', '.join(MODES)}")
    c = _conv(db, user, body.conversation_id, body.question)
    history = [(m.role, m.content) for m in c.messages][-8:]
    res = get_assistant().answer(body.question, history, mode=body.mode)
    db.add(Message(conversation_id=c.id, role="user", content=body.question))
    m = Message(conversation_id=c.id, role="assistant", content=res.answer, answerable=res.answerable,
                confidence=res.confidence, latency_ms=res.latency_ms, sources=res.sources, trace=res.trace)
    db.add(m)
    db.commit()
    return c, m, res


def _out(c: Conversation, m: Message, res) -> dict:
    return {"conversation_id": c.id, "message_id": m.id, "answer": res.answer, "answerable": res.answerable,
            "confidence": res.confidence, "sources": res.sources, "related": res.related, "latency_ms": res.latency_ms,
            "degraded": res.degraded, "trace": res.trace}


@router.post("/ask", dependencies=[Depends(limiter("chat"))])
def ask(body: AskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c, m, res = _ask(db, user, body)
    return _out(c, m, res)


@router.post("/stream", dependencies=[Depends(limiter("chat"))])
def stream(body: AskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Server-sent events: `token` events with the answer text as it is produced, then one `done` event with the
    sources and the trace. The answer is produced and verified first, then streamed, so a refused or unverified answer
    is never shown part-way."""
    c, m, res = _ask(db, user, body)

    def gen():
        words = res.answer.split(" ")
        for i in range(0, len(words), 4):
            yield f"event: token\ndata: {json.dumps(' '.join(words[i:i + 4]) + (' ' if i + 4 < len(words) else ''))}\n\n"
        yield f"event: done\ndata: {json.dumps(_out(c, m, res), default=str)}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.get("/conversations")
def conversations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = select(Conversation).order_by(Conversation.created_at.desc()).limit(100)
    if user.role != "admin":
        q = q.where(Conversation.user_id == user.id)
    return [{"id": c.id, "title": c.title, "created_at": c.created_at, "messages": len(c.messages), "is_demo": c.is_demo}
            for c in db.scalars(q)]


@router.get("/conversations/{cid}")
def conversation(cid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = _conv(db, user, cid, "")
    return {"id": c.id, "title": c.title, "messages": [
        {"id": m.id, "role": m.role, "content": m.content, "answerable": m.answerable, "confidence": m.confidence,
         "sources": m.sources, "feedback": m.feedback, "created_at": m.created_at} for m in c.messages]}


@router.delete("/conversations/{cid}", status_code=204)
def delete_conversation(cid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.delete(_conv(db, user, cid, ""))
    db.commit()


@router.post("/messages/{mid}/feedback")
def feedback(mid: str, body: FeedbackIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    m = db.get(Message, mid)
    if m is None or m.role != "assistant":
        raise HTTPException(404, "Message not found")
    _conv(db, user, m.conversation_id, "")
    m.feedback = body.value or None
    db.commit()
    return {"id": m.id, "feedback": m.feedback}
