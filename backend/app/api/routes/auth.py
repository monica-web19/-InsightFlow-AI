from datetime import datetime, timezone
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
import httpx
import jwt
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import get_settings
from app.database.session import get_db
from app.models.analytics import ActivityLog
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    GoogleAuthUrlResponse,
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

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://www.googleapis.com/oauth2/v3/userinfo"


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
    db.add(user)
    db.commit()
    db.refresh(user)

    seed_starter_workspace(db, user)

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
            detail="This account uses Google Sign-In. Please click 'Continue with Google' or reset your password.",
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


@router.get("/google/login", response_model=GoogleAuthUrlResponse)
def google_login_url():
    """Return the Google OAuth 2.0 consent URL when configured."""
    if not settings.is_google_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Google OAuth is not configured yet. Set GOOGLE_CLIENT_ID, "
                "GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI in your .env file."
            ),
        )

    state = create_scoped_token(subject="google_oauth", scope="oauth_state", expires_minutes=10)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
        "state": state,
    }
    return GoogleAuthUrlResponse(
        auth_url=f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}",
        configured=True,
    )


@router.get("/google/callback")
async def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Handle Google OAuth 2.0 callback, exchange code for user profile, and issue JWT."""
    frontend_signin = f"{settings.frontend_url.rstrip('/')}/signin"

    if error:
        return RedirectResponse(url=f"{frontend_signin}?{urlencode({'oauth_error': error})}")

    if not settings.is_google_oauth_configured:
        return RedirectResponse(
            url=f"{frontend_signin}?{urlencode({'oauth_error': 'Google OAuth is not configured on the server.'})}"
        )

    if not code or not state:
        return RedirectResponse(
            url=f"{frontend_signin}?{urlencode({'oauth_error': 'Missing OAuth authorization code or state.'})}"
        )

    try:
        state_payload = decode_token(state)
        if state_payload.get("scope") != "oauth_state":
            raise ValueError("Invalid OAuth state scope")
    except (jwt.PyJWTError, ValueError):
        return RedirectResponse(
            url=f"{frontend_signin}?{urlencode({'oauth_error': 'Invalid or expired OAuth state. Please try again.'})}"
        )

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            return RedirectResponse(
                url=f"{frontend_signin}?{urlencode({'oauth_error': 'Failed to exchange Google authorization code.'})}"
            )

        token_data = token_resp.json()
        google_access_token = token_data.get("access_token")
        if not google_access_token:
            return RedirectResponse(
                url=f"{frontend_signin}?{urlencode({'oauth_error': 'Google did not return an access token.'})}"
            )

        userinfo_resp = await client.get(
            GOOGLE_USERINFO_ENDPOINT,
            headers={"Authorization": f"Bearer {google_access_token}"},
        )
        if userinfo_resp.status_code != 200:
            return RedirectResponse(
                url=f"{frontend_signin}?{urlencode({'oauth_error': 'Failed to retrieve Google user profile.'})}"
            )

        profile = userinfo_resp.json()

    email = (profile.get("email") or "").lower().strip()
    email_verified = profile.get("email_verified", False)
    google_sub = profile.get("sub")
    full_name = profile.get("name") or email.split("@")[0]
    avatar_url = profile.get("picture")

    if not email or not email_verified or not google_sub:
        return RedirectResponse(
            url=f"{frontend_signin}?{urlencode({'oauth_error': 'A verified Google email address is required.'})}"
        )

    user = db.query(User).filter((User.google_sub == google_sub) | (User.email == email)).first()
    now = datetime.now(timezone.utc)

    if not user:
        user = User(
            full_name=full_name,
            email=email,
            hashed_password=None,
            auth_provider="google",
            google_sub=google_sub,
            avatar_url=avatar_url,
            accepted_terms=True,
            last_login_at=now,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        seed_starter_workspace(db, user)
    else:
        user.google_sub = user.google_sub or google_sub
        user.avatar_url = avatar_url or user.avatar_url
        user.last_login_at = now
        db.add(
            ActivityLog(
                user_id=user.id,
                action="Signed in with Google OAuth",
                category="auth",
                detail="Verified Google identity",
            )
        )
        db.commit()
        db.refresh(user)

    jwt_token, expires_in = create_access_token(
        subject=user.id,
        remember_me=True,
        extra_claims={"email": user.email},
    )
    callback_url = f"{settings.frontend_url.rstrip('/')}/oauth/callback#token={jwt_token}&expires_in={expires_in}"
    return RedirectResponse(url=callback_url)
