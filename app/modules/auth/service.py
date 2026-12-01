import secrets
import uuid

import jwt
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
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
from app.modules.auth.exceptions import (
    EmailAlreadyRegistered,
    EmailAlreadyVerified,
    EmailNotVerified,
    InactiveAccount,
    InvalidCredentials,
    InvalidRefreshToken,
    InvalidVerificationCode,
    RefreshTokenRevoked,
    VerificationResendCooldown,
)
from app.modules.auth.schemas import TokenResponse
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserCreate
from app.tasks.email import send_verification_email_task


class AuthService:
    def __init__(
        self,
        db: AsyncSession,
        user_repo: UserRepository,
        redis: RedisManager,
    ) -> None:
        self.db = db
        self.user_repo = user_repo
        self.redis = redis

    async def _issue_verification_otp(self, email: str) -> None:
        # Cryptographically secure 6-digit OTP (000000 - 999999)
        code = f"{secrets.randbelow(1_000_000):06d}"
        await self.redis.store_otp(email, code, settings.OTP_EXPIRE_SECONDS)
        await self.redis.acquire_otp_cooldown(
            email, settings.OTP_RESEND_COOLDOWN_SECONDS
        )
        send_verification_email_task.delay(to_email=email, code=code)

    async def register(self, payload: UserCreate) -> User:
        existing_user = await self.user_repo.get_by_email(payload.email)
        if existing_user:
            raise EmailAlreadyRegistered()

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
        except IntegrityError:
            await self.db.rollback()
            raise EmailAlreadyRegistered()

        await self._issue_verification_otp(user.email)
        return user

    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self.user_repo.get_by_email(email.strip().lower())
        if not user or not await run_in_threadpool(
            verify_password, password, user.hashed_password
        ):
            raise InvalidCredentials()

        if not user.is_active:
            raise InactiveAccount()

        if not user.is_verified:
            raise EmailNotVerified()

        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
        )

    async def refresh(self, refresh_token: str) -> TokenResponse:
        try:
            payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
        except jwt.PyJWTError:
            raise InvalidRefreshToken()

        revoked_now = await self.redis.blacklist_token_once(
            payload.jti, get_remaining_ttl(payload)
        )
        if not revoked_now:
            raise RefreshTokenRevoked()

        try:
            user_id = uuid.UUID(payload.sub)
        except ValueError:
            raise InvalidRefreshToken("Invalid token subject.")

        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise InvalidRefreshToken("User not found or inactive.")

        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
        )

    async def logout(self, refresh_token: str) -> None:
        try:
            payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
            await self.redis.blacklist_token(payload.jti, get_remaining_ttl(payload))
        except jwt.PyJWTError:
            pass

    async def verify_email(self, email: str, code: str) -> None:
        user = await self.user_repo.get_by_email(email)
        if not user:
            raise InvalidVerificationCode()
        if user.is_verified:
            raise EmailAlreadyVerified()
        is_valid = await self.redis.verify_otp(
            email=email,
            code=code,
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            ttl_seconds=settings.OTP_EXPIRE_SECONDS,
        )
        if not is_valid:
            raise InvalidVerificationCode()
        await self.user_repo.mark_verified(user)
        await self.db.commit()

    async def resend_verification(self, email: str) -> None:
        user = await self.user_repo.get_by_email(email)
        # Return silently for unknown emails to prevent account enumeration
        if not user:
            return
        if user.is_verified:
            raise EmailAlreadyVerified()
        allowed = await self.redis.acquire_otp_cooldown(
            email, settings.OTP_RESEND_COOLDOWN_SECONDS
        )
        if not allowed:
            raise VerificationResendCooldown()
        code = f"{secrets.randbelow(1_000_000):06d}"
        await self.redis.store_otp(email, code, settings.OTP_EXPIRE_SECONDS)
        send_verification_email_task.delay(to_email=email, code=code)
