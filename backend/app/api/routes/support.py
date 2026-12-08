from datetime import datetime, timezone
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.analytics import ActivityLog, SupportRequest
from app.models.user import User

router = APIRouter(prefix="/support", tags=["Help & Support"])


class CreateSupportRequest(BaseModel):
    category: str = Field(default="support", pattern="^(support|feedback|bug)$")
    subject: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=10, max_length=3000)
    page_context: str = Field(default="", max_length=120)


@router.get("")
def list_support_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(SupportRequest)
        .filter(SupportRequest.user_id == current_user.id)
        .order_by(SupportRequest.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": item.id,
            "category": item.category,
            "subject": item.subject,
            "message": item.message,
            "page_context": item.page_context,
            "status": item.status,
            "created_at": item.created_at.isoformat(),
        }
        for item in items
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_support_request(
    payload: CreateSupportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    req = SupportRequest(
        user_id=current_user.id,
        category=payload.category,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        page_context=payload.page_context.strip(),
        status="submitted",
        created_at=now,
    )
    db.add(req)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action=f"Submitted {payload.category} ticket: {req.subject}",
            category="support",
            detail="Stored in SQLite support_requests",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(req)
    return {
        "id": req.id,
        "category": req.category,
        "subject": req.subject,
        "message": req.message,
        "page_context": req.page_context,
        "status": req.status,
        "created_at": req.created_at.isoformat(),
    }
