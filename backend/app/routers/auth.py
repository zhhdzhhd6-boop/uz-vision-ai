"""Registration, login and development authentication."""

from __future__ import annotations

import re
import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas import LoginRequest, RegisterRequest, TokenOut, UserOut
from ..security import create_access_token, get_current_user, hash_password, verify_password
from ..services import audit

router = APIRouter(prefix="/auth", tags=["auth"])
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _token_response(db: Session, user: User, ip: str, action: str) -> TokenOut:
    audit(db, user_id=user.id, action=action, target=user.email, ip=ip)
    db.commit()
    return TokenOut(
        access_token=create_access_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenOut:
    email = payload.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Email formati noto'g'ri")
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Bu email allaqachon ro'yxatdan o'tgan")
    user = User(
        email=email,
        name=payload.name.strip() or email.split("@")[0],
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    db.flush()
    return _token_response(db, user, ip="", action="auth.register")


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email yoki parol noto'g'ri")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Hisob faol emas")
    return _token_response(db, user, ip="", action="auth.login")


@router.post("/dev-login", response_model=TokenOut)
def dev_login(db: Session = Depends(get_db)) -> TokenOut:
    """Create or reuse the local development director account.

    Disabled automatically when DEV_AUTH_ENABLED=false (production default).
    """
    if not settings.dev_auth_enabled:
        raise HTTPException(status_code=404, detail="Dev auth o'chirilgan")
    email = "director@uzvision.local"
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(
            email=email,
            name="Demo Director",
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role="admin",
        )
        db.add(user)
        db.flush()
    return _token_response(db, user, ip="", action="auth.dev_login")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
