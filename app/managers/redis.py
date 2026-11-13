import redis.asyncio as aioredis

from app.core.config import settings


class RedisManager:
    """Thin async wrapper around a Redis connection pool."""

    def __init__(self, redis_url: str) -> None:
        """Store the Redis connection URL; call connect() before executing commands."""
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
        """Store a revoked token JTI in Redis until its natural expiration."""
        if ttl_seconds > 0:
            await self._get_client().set(f"blacklist:{jti}", "1", ex=ttl_seconds)

    async def is_token_blacklisted(self, jti: str) -> bool:
        """Check whether a token JTI exists in the blacklist."""
        return bool(await self._get_client().exists(f"blacklist:{jti}"))

    async def next_asset_id(self) -> int:
        """Atomically increment and return the shared asset ID counter."""
        return await self._get_client().incr("asset:id:counter")


redis_manager = RedisManager(settings.REDIS_URL)