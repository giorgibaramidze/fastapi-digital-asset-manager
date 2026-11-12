import uuid
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import jwt
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from pydantic import BaseModel

from app.core.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
password_hasher = PasswordHash.recommended()


class TokenType(StrEnum):
    """Distinguishes access tokens from refresh tokens."""

    ACCESS = "access"
    REFRESH = "refresh"


class TokenPayload(BaseModel):
    """Validated claims extracted from a decoded JWT."""

    sub: str
    type: TokenType
    jti: str
    iat: int
    exp: int


def hash_password(plain_password: str) -> str:
    """Return an Argon2 hash of the plain-text password."""
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against its stored hash."""
    return password_hasher.verify(plain_password, hashed_password)


def _create_token(
    subject: str | uuid.UUID,
    token_type: TokenType,
    expires_delta: timedelta,
) -> str:
    """Generate a signed JWT with standard claims."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type.value,
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_access_token(user_id: str | uuid.UUID) -> str:
    """Create a short-lived access token."""
    return _create_token(
        user_id,
        TokenType.ACCESS,
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(user_id: str | uuid.UUID) -> str:
    """Create a long-lived refresh token."""
    return _create_token(
        user_id,
        TokenType.REFRESH,
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str, expected_type: TokenType) -> TokenPayload:
    """Decode a JWT and verify its signature, required claims, and token type."""
    data = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
        options={"require": ["sub", "type", "jti", "iat", "exp"]},
    )
    payload = TokenPayload(**data)
    if payload.type != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type.")
    return payload


def get_remaining_ttl(payload: TokenPayload) -> int:
    """Return remaining token lifetime in seconds (minimum 1)."""
    now_ts = int(datetime.now(UTC).timestamp())
    return max(payload.exp - now_ts, 1)
