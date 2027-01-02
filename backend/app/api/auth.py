from datetime import datetime, timezone
from urllib.parse import urlencode

import bcrypt
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.auth.database import get_db
from app.auth.models import AuthIdentity, User
from app.auth.session import (
    create_oauth_state,
    create_session_token,
    get_session_user_id,
    verify_oauth_state,
)
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def set_session_cookie(response: Response, user_id: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=create_session_token(user_id),
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=settings.auth_session_hours * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )


def user_response(user: User) -> dict:
    identities = [
        {"provider": identity.provider, "provider_subject": identity.provider_subject}
        for identity in user.identities
    ]
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "email_verified": user.email_verified_at is not None,
        "identities": identities,
    }


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = get_session_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    user = db.get(User, user_id)
    if not user or user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


@router.post("/register")
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    email = normalize_email(str(body.email))
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(
        email=email,
        full_name=body.full_name,
        email_verified_at=None,
        status="ACTIVE",
    )
    db.add(user)
    db.flush()
    db.add(
        AuthIdentity(
            user_id=user.id,
            provider="EMAIL_PASSWORD",
            provider_subject=email,
            password_hash=hash_password(body.password),
        )
    )
    db.commit()
    db.refresh(user)

    response = JSONResponse(
        content={
            "user": user_response(user),
            "message": "Account created",
        },
        status_code=201,
    )
    set_session_cookie(response, user.id)
    return response


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    email = normalize_email(str(body.email))
    user = db.query(User).filter(User.email == email).first()
    identity = (
        db.query(AuthIdentity)
        .filter(
            AuthIdentity.user_id == user.id,
            AuthIdentity.provider == "EMAIL_PASSWORD",
        )
        .first()
        if user
        else None
    )
    if not identity or not identity.password_hash or not verify_password(
        body.password, identity.password_hash
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    response = JSONResponse(
        content={
            "user": user_response(user),
            "message": "Login successful",
        }
    )
    set_session_cookie(response, user.id)
    return response


@router.post("/logout")
def logout(response: Response):
    clear_session_cookie(response)
    return {"message": "Logged out"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_response(user)


@router.get("/identities")
def identities(user: User = Depends(get_current_user)):
    return {
        "identities": [
            {"provider": identity.provider, "provider_subject": identity.provider_subject}
            for identity in user.identities
        ]
    }


@router.delete("/identities/{provider}")
def disconnect_identity(
    provider: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    provider = provider.upper()
    if provider not in {"EMAIL_PASSWORD", "GOOGLE"}:
        raise HTTPException(status_code=400, detail="Unsupported authentication method")

    identity = next(
        (item for item in user.identities if item.provider == provider),
        None,
    )
    if not identity:
        raise HTTPException(status_code=404, detail="Authentication method not linked")
    if len(user.identities) <= 1:
        raise HTTPException(
            status_code=409,
            detail="Cannot disconnect the last usable login method",
        )

    db.delete(identity)
    db.commit()
    db.refresh(user)
    return {"message": "Authentication method disconnected", "identities": [
        {"provider": item.provider, "provider_subject": item.provider_subject}
        for item in user.identities
    ]}


@router.get("/google/start")
def google_start(request: Request):
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(
            status_code=503,
            detail="Google OAuth is not configured",
        )

    state = create_oauth_state()
    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    response = RedirectResponse(
        url=f"https://accounts.google.com/o/oauth2/v2/auth?{query}",
        status_code=307,
    )
    response.set_cookie(
        key="google_oauth_state",
        value=state,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=600,
        path="/api/auth/google",
    )
    return response


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    if error:
        return RedirectResponse(
            url=f"{settings.frontend_url.rstrip('/')}/login?auth_error={error}",
            status_code=307,
        )
    if not code or not state:
        raise HTTPException(status_code=400, detail="Invalid Google OAuth callback")

    state_cookie = request.cookies.get("google_oauth_state")
    if not verify_oauth_state(state, state_cookie):
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_response.status_code != 200:
            raise HTTPException(status_code=401, detail="Google authorization failed")

        token_data = token_response.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(status_code=401, detail="Google did not return an access token")

        profile_response = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )

    if profile_response.status_code != 200:
        raise HTTPException(status_code=401, detail="Could not retrieve Google profile")

    profile = profile_response.json()
    subject = profile.get("sub")
    email = profile.get("email")
    email_verified = profile.get("email_verified")
    if not subject or not email or email_verified is not True:
        raise HTTPException(
            status_code=401,
            detail="Google account email is missing or not verified",
        )

    email = normalize_email(email)
    google_identity = (
        db.query(AuthIdentity)
        .filter(
            AuthIdentity.provider == "GOOGLE",
            AuthIdentity.provider_subject == subject,
        )
        .first()
    )
    if google_identity:
        user = google_identity.user
    else:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                full_name=profile.get("name"),
                email_verified_at=datetime.now(timezone.utc),
                status="ACTIVE",
            )
            db.add(user)
            db.flush()
        elif user.email_verified_at is None:
            user.email_verified_at = datetime.now(timezone.utc)

        db.add(
            AuthIdentity(
                user_id=user.id,
                provider="GOOGLE",
                provider_subject=subject,
                password_hash=None,
            )
        )
        db.commit()
        db.refresh(user)

    response = RedirectResponse(
        url=f"{settings.frontend_url.rstrip('/')}/dashboard?authenticated=1",
        status_code=307,
    )
    set_session_cookie(response, user.id)
    response.delete_cookie(
        key="google_oauth_state",
        secure=settings.app_env == "production",
        samesite="lax",
        path="/api/auth/google",
    )
    return response
