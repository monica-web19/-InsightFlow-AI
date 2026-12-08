from datetime import datetime, timezone
import shutil
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import get_settings
from app.database.session import get_db
from app.models.analytics import ActivityLog, UserPreferences
from app.models.user import User
from app.utils.security import hash_password, verify_password

router = APIRouter(prefix="/settings", tags=["User Settings & Preferences"])
settings = get_settings()


def get_or_create_preferences(db: Session, user_id: int) -> UserPreferences:
    prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user_id).first()
    if not prefs:
        prefs = UserPreferences(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


class UpdatePreferencesRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=512000)
    theme_preference: str | None = Field(default=None, pattern="^(dark|light)$")
    response_style: str | None = Field(default=None, pattern="^(concise|balanced|executive|technical)$")
    explanation_detail: str | None = Field(default=None, pattern="^(brief|standard|detailed)$")
    default_dataset_behavior: str | None = Field(default=None, pattern="^(latest|cleaned_first|ask)$")
    auto_clean_on_upload: bool | None = None
    preferred_export_format: str | None = Field(default=None, pattern="^(PDF|XLSX|CSV|Markdown)$")
    rag_top_k: int | None = Field(default=None, ge=2, le=15)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class DeleteAccountRequest(BaseModel):
    confirmation: str = Field(..., min_length=2)


@router.get("/preferences")
def get_user_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = get_or_create_preferences(db, current_user.id)
    return {
        "profile": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "avatar_url": current_user.avatar_url,
            "auth_provider": current_user.auth_provider,
            "theme_preference": current_user.theme_preference,
            "created_at": current_user.created_at.isoformat(),
            "last_login_at": current_user.last_login_at.isoformat() if current_user.last_login_at else None,
        },
        "preferences": {
            "response_style": prefs.response_style,
            "explanation_detail": prefs.explanation_detail,
            "default_dataset_behavior": prefs.default_dataset_behavior,
            "auto_clean_on_upload": prefs.auto_clean_on_upload,
            "preferred_export_format": prefs.preferred_export_format,
            "rag_top_k": prefs.rag_top_k,
            "updated_at": prefs.updated_at.isoformat(),
        },
    }


@router.put("/preferences")
def update_user_preferences(
    payload: UpdatePreferencesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    prefs = get_or_create_preferences(db, current_user.id)

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.avatar_url is not None:
        current_user.avatar_url = payload.avatar_url.strip() or None
    if payload.theme_preference is not None:
        current_user.theme_preference = payload.theme_preference

    if payload.response_style is not None:
        prefs.response_style = payload.response_style
    if payload.explanation_detail is not None:
        prefs.explanation_detail = payload.explanation_detail
    if payload.default_dataset_behavior is not None:
        prefs.default_dataset_behavior = payload.default_dataset_behavior
    if payload.auto_clean_on_upload is not None:
        prefs.auto_clean_on_upload = payload.auto_clean_on_upload
    if payload.preferred_export_format is not None:
        prefs.preferred_export_format = payload.preferred_export_format
    if payload.rag_top_k is not None:
        prefs.rag_top_k = payload.rag_top_k

    prefs.updated_at = now
    current_user.updated_at = now
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action="Updated account settings & AI preferences",
            category="settings",
            detail=f"Theme: {current_user.theme_preference} • Style: {prefs.response_style}",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(current_user)
    db.refresh(prefs)
    return get_user_preferences(current_user=current_user, db=db)


@router.post("/password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.hashed_password:
        if not verify_password(payload.current_password, current_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
    current_user.hashed_password = hash_password(payload.new_password)
    current_user.updated_at = datetime.now(timezone.utc)
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action="Changed account password",
            category="auth",
            detail="Password updated from Security settings",
        )
    )
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/sessions/revoke-all")
def revoke_all_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Invalidate all existing JWT tokens for this user by incrementing token_version."""
    current_user.token_version = int(getattr(current_user, "token_version", 1)) + 1
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action="Signed out of all active sessions",
            category="auth",
            detail="Revoked all previously issued access tokens",
        )
    )
    db.commit()
    return {"message": "All sessions have been revoked. Please sign in again."}


@router.delete("/account")
def delete_account(
    payload: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.confirmation.strip().upper() != "DELETE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please type DELETE to confirm permanent account deletion.",
        )
    uid = current_user.id
    db.delete(current_user)
    db.commit()

    user_dir = settings.storage_root / "users" / str(uid)
    if user_dir.exists():
        shutil.rmtree(user_dir, ignore_errors=True)
    return {"message": "Your account and all associated data have been permanently deleted."}
