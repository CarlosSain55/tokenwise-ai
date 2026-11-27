"""Bearer-token authentication.

The web app signs users in with Google/GitHub (Auth.js) and then issues a short-lived
HS256 token (see apps/web/src/app/api/token/route.ts). The API only verifies that
token; it never sees OAuth credentials or passwords.
"""

from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db

ALGORITHM = "HS256"


@dataclass(frozen=True)
class TokenUser:
    """Identity carried by a verified token."""

    subject: str  # stable provider id, e.g. "github:12345"
    email: str | None
    name: str | None


def bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


def decode_token(token: str) -> TokenUser | None:
    """Verify signature, issuer, audience and expiry. Returns None when invalid."""
    if not settings.api_token_secret:
        return None
    try:
        claims = jwt.decode(
            token,
            settings.api_token_secret,
            algorithms=[ALGORITHM],
            audience=settings.api_token_audience,
            issuer=settings.api_token_issuer,
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.PyJWTError:
        return None
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject or len(subject) > 200:
        return None
    return TokenUser(
        subject=subject,
        email=_short(claims.get("email")),
        name=_short(claims.get("name")),
    )


def _short(value: object) -> str | None:
    return value[:200] if isinstance(value, str) and value else None


def auth_enabled() -> bool:
    return bool(settings.api_token_secret)


def get_optional_user(request: Request, db: Annotated[Session, Depends(get_db)]):
    """The signed-in user (DB row, created on first visit), or None for guests.

    A token that is present but invalid is rejected with 401 rather than silently
    downgraded, so an expired session is noticed instead of losing history.
    """
    from app.db.users import upsert_user  # local import avoids a cycle

    token = bearer_token(request.headers.get("authorization"))
    if token is None:
        return None
    identity = decode_token(token)
    if identity is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "INVALID_TOKEN", "message": "Your session expired. Sign in again."},
        )
    return upsert_user(db, identity)


def require_admin(user: Annotated[object, Depends(get_optional_user)]):
    """Signed-in user whose email is listed in ADMIN_EMAILS."""
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "LOGIN_REQUIRED", "message": "Sign in as an admin to see this."},
        )
    if not settings.is_admin_email(getattr(user, "email", None)):
        raise HTTPException(
            status_code=403,
            detail={"code": "ADMIN_ONLY", "message": "Only admins can see this."},
        )
    return user


def require_user(user: Annotated[object, Depends(get_optional_user)]):
    if user is None:
        raise HTTPException(
            status_code=401,
            detail={"code": "LOGIN_REQUIRED", "message": "Sign in to use this feature."},
        )
    return user
