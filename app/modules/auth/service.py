import uuid

import jwt
from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_remaining_ttl,
    hash_password,
    verify_password,
)
from app.managers.redis import RedisManager
from app.modules.auth.schemas import TokenResponse
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate


class AuthService:
    """Handles user registration, login, token rotation, and logout."""

    def __init__(
        self,
        db: AsyncSession,
        user_repo: UserRepository,
        redis: RedisManager,
    ) -> None:
        self.db = db
        self.user_repo = user_repo
        self.redis = redis

    async def register(self, payload: UserCreate) -> User:
        """Create and commit a new user account."""
        existing_user = await self.user_repo.get_by_email(payload.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered.",
            )

        hashed = await run_in_threadpool(hash_password, payload.password)
        user = User(
            email=payload.email,
            hashed_password=hashed,
            first_name=payload.first_name,
            last_name=payload.last_name,
        )

        await self.user_repo.create(user)
        await self.db.commit()
        return user

    async def login(self, email: str, password: str) -> TokenResponse:
        """Authenticate credentials and issue an access/refresh token pair."""
        user = await self.user_repo.get_by_email(email.strip().lower())
        if not user or not await run_in_threadpool(
            verify_password, password, user.hashed_password
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive.",
            )

        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
        )

    async def refresh(self, refresh_token: str) -> TokenResponse:
        """Rotate a valid refresh token for a new token pair."""
        try:
            payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
        except jwt.PyJWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token.",
            )

        if await self.redis.is_token_blacklisted(payload.jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked.",
            )

        await self.redis.blacklist_token(payload.jti, get_remaining_ttl(payload))

        try:
            user_id = uuid.UUID(payload.sub)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token subject.",
            )

        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive.",
            )

        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
        )

    async def logout(self, refresh_token: str) -> None:
        """Blacklist the provided refresh token until expiration."""
        try:
            payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
            await self.redis.blacklist_token(payload.jti, get_remaining_ttl(payload))
        except jwt.PyJWTError:
            pass