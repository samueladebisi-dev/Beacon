from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import User
from ..ratelimit import limiter
from ..schemas import LoginIn
from ..security import current_user, hash_password, make_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
_DUMMY = hash_password("not-a-real-password")  # compared when the user is unknown, so timing does not reveal accounts


def public(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role}


@router.post("/login", dependencies=[Depends(limiter("login"))])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    ok = verify_password(body.password, u.password_hash if u else _DUMMY)
    if not (u and ok and u.is_active):
        audit(db, None, "login.failed", body.email[:120], request=request)
        raise HTTPException(401, "Incorrect email or password")
    audit(db, u, "login", request=request)
    return {"access_token": make_token(u), "token_type": "bearer", "user": public(u)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return public(user)
