import redis.asyncio as aioredis

from app.core.config import Settings


class RedisManager:
    """Encapsulates async Redis operations with a private client."""

    def __init__(self, settings: Settings) -> None:
        """Initialize the Redis client from application settings."""
        self._client: aioredis.Redis = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )

    async def blacklist_token(self, jti: str, ttl_seconds: int) -> None:
        """Store a revoked token JTI in Redis until its natural expiration."""
        if ttl_seconds > 0:
            await self._client.set(f"blacklist:{jti}", "1", ex=ttl_seconds)

    async def is_token_blacklisted(self, jti: str) -> bool:
        """Check whether a token JTI exists in the blacklist."""
        return bool(await self._client.exists(f"blacklist:{jti}"))

    async def next_asset_id(self) -> int:
        """Atomically increment and return the shared asset ID counter."""
        return await self._client.incr("asset:id:counter")

    async def close(self) -> None:
        """Close the underlying Redis connection pool."""
        await self._client.aclose()