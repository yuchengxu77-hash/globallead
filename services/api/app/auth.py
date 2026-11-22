import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import database
from .models import LoginSession, Organization, User
from .schemas import Login, Profile
from .security import require_write_header

router = APIRouter(prefix="/auth", tags=["Authentication"])
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(secrets.token_urlsafe(32))
cookie_secure = os.getenv("COOKIE_SECURE", "true").lower() != "false"
cookie = "__Host-globallead" if cookie_secure else "globallead_session"
duration = timedelta(hours=12)
Db = Annotated[Session, Depends(database)]


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def find_session(request: Request, db: Session):
    token = request.cookies.get(cookie)
    if not token or len(token) != 43:
        return None
    return db.scalar(select(LoginSession).where(LoginSession.token_hash == digest(token)))


def current_user(request: Request, db: Db) -> User:
    session = find_session(request, db)
    if session and session.expires_at > datetime.now(timezone.utc):
        user = db.get(User, session.user_id)
        if user and user.active:
            return user
    raise HTTPException(401, "请先登录")


CurrentUser = Annotated[User, Depends(current_user)]


def profile(user: User, db: Session) -> Profile:
    organization = db.get(Organization, user.organization_id)
    return Profile(id=user.id, email=user.email, role=user.role, organization=organization.name)


@router.post("/login", response_model=Profile, dependencies=[Depends(require_write_header)])
def login(data: Login, request: Request, response: Response, db: Db):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not passwords.verify(data.password, user.password_hash if user else dummy_hash) or not user or not user.active:
        raise HTTPException(401, "邮箱或密码错误")
    previous = find_session(request, db)
    if previous:
        db.delete(previous)
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.execute(delete(LoginSession).where(
        LoginSession.user_id == user.id, LoginSession.expires_at <= now
    ))
    db.add(LoginSession(
        user_id=user.id,
        token_hash=digest(token),
        expires_at=now + duration,
    ))
    db.commit()
    response.set_cookie(
        cookie, token, max_age=int(duration.total_seconds()), httponly=True,
        secure=cookie_secure, samesite="lax", path="/",
    )
    return profile(user, db)


@router.get("/me", response_model=Profile)
def me(user: CurrentUser, db: Db):
    return profile(user, db)


@router.post("/logout", status_code=204, dependencies=[Depends(require_write_header)])
def logout(request: Request, response: Response, db: Db):
    session = find_session(request, db)
    if session:
        db.delete(session)
        db.commit()
    response.delete_cookie(cookie, path="/", secure=cookie_secure, httponly=True, samesite="lax")
