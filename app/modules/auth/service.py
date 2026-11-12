from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    hash_password,
)
from app.managers.redis import RedisManager
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate


class AuthService:
    """Handles user registration, login, token rotation, and logout."""

    def __init__(
        self,
        db: AsyncSession,
        user_repo: UserRepository,
        # redis: RedisManager,
    ) -> None:
        self.db = db
        self.user_repo = user_repo
        # self.redis = redis

    async def register(self, payload: UserCreate) -> User:
        """Create and commit a new user account."""
        hashed = await run_in_threadpool(hash_password, payload.password)
        user = User(
            email=payload.email,
            hashed_password=hashed,
            first_name=payload.first_name,
            last_name=payload.last_name,
        )

        try:
            await self.user_repo.create(user)
            await self.db.commit()
            return user
        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered.",
            )