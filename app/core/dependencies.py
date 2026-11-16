from typing import Annotated

from fastapi import Depends

from app.core.security import oauth2_scheme
from app.managers.redis import RedisManager, redis_manager


def get_redis() -> RedisManager:
    """Return the shared RedisManager instance."""
    return redis_manager


RedisDep = Annotated[RedisManager, Depends(get_redis)]
TokenDep = Annotated[str, Depends(oauth2_scheme)]