from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditLog, User


def audit(db: Session, user: User | None, action: str, target: str = "", detail: dict | None = None,
          request: Request | None = None) -> None:
    db.add(AuditLog(actor=user.email if user else "system", action=action, target=target[:255], detail=detail or {},
                    ip=(request.client.host if request and request.client else "")))
    db.commit()
