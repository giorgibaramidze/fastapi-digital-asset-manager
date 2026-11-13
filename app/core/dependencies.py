import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status

from app.core.security import TokenType, decode_token, oauth2_scheme
from app.managers.redis import RedisManager, redis_manager
from app.modules.auth.service import AuthService
from app.modules.users.dependencies import UserRepoDep
from app.modules.users.models import User


def get_redis() -> RedisManager:
    """Return the shared RedisManager instance."""
    return redis_manager


RedisDep = Annotated[RedisManager, Depends(get_redis)]
TokenDep = Annotated[str, Depends(oauth2_scheme)]


def get_auth_service(
    user_repo: UserRepoDep,
    redis: RedisDep,
) -> AuthService:
    """Provide AuthService wired with the request DB session, repository, and Redis."""
    return AuthService(db=user_repo.db, user_repo=user_repo, redis=redis)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    token: TokenDep,
    user_repo: UserRepoDep,
) -> User:
    """Validate JWT access token and return the active user."""
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token, expected_type=TokenType.ACCESS)
    except jwt.PyJWTError:
        raise credentials_exc

    try:
        user_id = uuid.UUID(payload.sub)
    except ValueError:
        raise credentials_exc

    user = await user_repo.get_by_id(user_id)
    if not user or not user.is_active:
        raise credentials_exc

    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]