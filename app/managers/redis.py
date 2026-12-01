import hmac

import redis.asyncio as aioredis

from app.core.config import settings


class RedisManager:
    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        self._client: aioredis.Redis | None = None

    async def connect(self) -> None:
        """Open the pool and ping Redis so startup fails fast."""
        if not self._client:
            self._client = aioredis.from_url(self._redis_url, decode_responses=True)
            await self._client.ping()

    async def disconnect(self) -> None:
        """Close the underlying Redis connection pool."""
        if self._client:
            await self._client.aclose()
            self._client = None

    def _get_client(self) -> aioredis.Redis:
        if not self._client:
            raise RuntimeError("RedisManager is not connected. Call connect() first.")
        return self._client

    async def blacklist_token(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds > 0:
            await self._get_client().set(f"blacklist:{jti}", "1", ex=ttl_seconds)

    async def blacklist_token_once(self, jti: str, ttl_seconds: int) -> bool:
        if ttl_seconds <= 0:
            return False
        # NX makes check-and-set atomic so concurrent refresh calls cannot reuse one token
        result = await self._get_client().set(
            f"blacklist:{jti}", "1", ex=ttl_seconds, nx=True
        )
        return bool(result)

    async def next_asset_id(self) -> int:
        return await self._get_client().incr("asset:id:counter")

    async def acquire_otp_cooldown(self, email: str, cooldown_seconds: int) -> bool:
        # NX atomically enforces a 60s gap between resend requests
        result = await self._get_client().set(
            f"otp:cooldown:{email}", "1", ex=cooldown_seconds, nx=True
        )
        return bool(result)

    async def store_otp(self, email: str, code: str, ttl_seconds: int) -> None:
        client = self._get_client()
        await client.set(f"otp:code:{email}", code, ex=ttl_seconds)
        await client.delete(f"otp:attempts:{email}")

    async def verify_otp(
        self,
        email: str,
        code: str,
        max_attempts: int,
        ttl_seconds: int,
    ) -> bool:
        client = self._get_client()
        code_key = f"otp:code:{email}"
        attempts_key = f"otp:attempts:{email}"
        stored_code = await client.get(code_key)
        if not stored_code:
            return False
        if hmac.compare_digest(stored_code, code):
            await client.delete(code_key, attempts_key)
            return True
        attempts = await client.incr(attempts_key)
        if attempts == 1:
            await client.expire(attempts_key, ttl_seconds)
        # Invalidate the OTP after max failed guesses to block brute-force attacks
        if attempts >= max_attempts:
            await client.delete(code_key, attempts_key)
        return False

redis_manager = RedisManager(settings.REDIS_URL)
