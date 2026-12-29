"""Accounts and sign-in. The web app keeps the token in a cookie that scripts can't read."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from .db import Db
from .models import SignIn, User

LIFETIME = timedelta(days=30)

router = APIRouter(tags=["accounts"])
hasher = PasswordHasher()
# Checked when the email is unknown, so that the answer takes as long as for a known one.
NOBODY = hasher.hash(secrets.token_urlsafe())


class Credentials(BaseModel):
    email: Annotated[
        str,
        Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$"),
        AfterValidator(lambda email: email.strip().lower()),
    ]
    password: str = Field(min_length=10, max_length=128)


class Token(BaseModel):
    token: str
    expires_at: datetime


class Me(BaseModel):
    email: str
    editor: bool


def fingerprint(token: str) -> bytes:
    # The token is long and random, so a fast hash is enough. Passwords need the slow one.
    return hashlib.sha256(token.encode()).digest()


def start_sign_in(db: Db, user: User) -> Token:
    token = Token(token=secrets.token_urlsafe(32), expires_at=datetime.now(UTC) + LIFETIME)
    db.execute(
        delete(SignIn).where(SignIn.user_id == user.id, SignIn.expires_at <= datetime.now(UTC))
    )
    db.add(
        SignIn(token_hash=fingerprint(token.token), user_id=user.id, expires_at=token.expires_at)
    )
    db.commit()
    return token


Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def find_visitor(db: Db, bearer: Bearer) -> User | None:
    if bearer is None:
        return None
    return db.scalar(
        select(User)
        .join(SignIn)
        .where(SignIn.token_hash == fingerprint(bearer.credentials), SignIn.expires_at > func.now())
    )


Visitor = Annotated[User | None, Depends(find_visitor)]


def require_learner(visitor: Visitor) -> User:
    if visitor is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in first.")
    return visitor


Learner = Annotated[User, Depends(require_learner)]


def require_editor(learner: Learner) -> User:
    if not learner.editor:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only editors can do this.")
    return learner


Editor = Annotated[User, Depends(require_editor)]


@router.post("/sign-up", status_code=status.HTTP_201_CREATED)
def sign_up(credentials: Credentials, db: Db) -> Token:
    user = User(email=credentials.email, password_hash=hasher.hash(credentials.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "There is already an account with this email."
        ) from None
    return start_sign_in(db, user)


@router.post("/sign-in")
def sign_in(credentials: Credentials, db: Db) -> Token:
    user = db.scalar(select(User).where(User.email == credentials.email))
    try:
        hasher.verify(user.password_hash if user else NOBODY, credentials.password)
    except VerifyMismatchError:
        user = None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The email or password is wrong.")
    return start_sign_in(db, user)


@router.post("/sign-out", status_code=status.HTTP_204_NO_CONTENT)
def sign_out(db: Db, bearer: Bearer) -> None:
    if bearer:
        db.execute(delete(SignIn).where(SignIn.token_hash == fingerprint(bearer.credentials)))
        db.commit()


@router.get("/me")
def me(learner: Learner) -> Me:
    return Me(email=learner.email, editor=learner.editor)
