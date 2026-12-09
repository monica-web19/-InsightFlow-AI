from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import get_settings
from app.database.session import get_db
from app.models.analytics import ActivityLog
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordRequest,
    SignInRequest,
    SignUpRequest,
    TokenResponse,
    UserResponse,
    UserUpdateRequest,
)
from app.utils.rate_limit import auth_rate_limiter
from app.utils.security import (
    create_access_token,
    create_scoped_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.utils.seeder import seed_starter_workspace

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(auth_rate_limiter)])
def sign_up(payload: SignUpRequest, db: Session = Depends(get_db)):
    """Register a new user account with bcrypt password hashing."""
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please sign in instead.",
        )

    now = datetime.now(timezone.utc)
    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        auth_provider="local",
        accepted_terms=payload.accepted_terms,
        last_login_at=now,
    )
    try:
        db.add(user)
        db.flush()
        seed_starter_workspace(db, user)
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please sign in instead.",
        ) from exc

    token, expires_in = create_access_token(
        subject=user.id,
        remember_me=False,
        extra_claims={"email": user.email, "tv": user.token_version},
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/signin", response_model=TokenResponse, dependencies=[Depends(auth_rate_limiter)])
def sign_in(payload: SignInRequest, db: Session = Depends(get_db)):
    """Authenticate an existing user with email and password."""
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No password is set for this account. Please reset your password to sign in.",
        )

    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Contact support.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.add(
        ActivityLog(
            user_id=user.id,
            action="Signed in to InsightFlow AI",
            category="auth",
            detail="Session authenticated via email & password",
        )
    )
    db.commit()
    db.refresh(user)

    token, expires_in = create_access_token(
        subject=user.id,
        remember_me=payload.remember_me,
        extra_claims={"email": user.email, "tv": user.token_version},
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Record user sign-out event."""
    db.add(
        ActivityLog(
            user_id=current_user.id,
            action="Signed out",
            category="auth",
            detail="User session closed",
        )
    )
    db.commit()
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update authenticated user's display name or theme preference."""
    if payload.full_name is not None:
        current_user.full_name = " ".join(payload.full_name.strip().split())
    if payload.theme_preference is not None:
        current_user.theme_preference = payload.theme_preference

    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Initiate a password reset flow safely without leaking account existence."""
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()

    reset_token = None
    if user and settings.app_env == "development" and settings.debug:
        reset_token = create_scoped_token(
            subject=str(user.id),
            scope="password_reset",
            expires_minutes=15,
        )

    return MessageResponse(
        message="If an account matches that email address, password reset instructions have been prepared.",
        reset_token=reset_token,
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Reset user password using a valid short-lived reset token."""
    try:
        decoded = decode_token(payload.token)
        if decoded.get("scope") != "password_reset":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid password reset token.",
            )
        user_id = int(decoded["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token is invalid or has expired.",
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")

    user.hashed_password = hash_password(payload.new_password)
    db.add(
        ActivityLog(
            user_id=user.id,
            action="Password updated",
            category="auth",
            detail="Password reset completed",
        )
    )
    db.commit()
    return MessageResponse(message="Password has been reset successfully. You can now sign in.")
