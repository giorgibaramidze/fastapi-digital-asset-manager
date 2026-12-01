import uuid
from typing import Annotated

import jwt
from fastapi import Depends

from app.core.dependencies import RedisDep, TokenDep
from app.core.security import TokenType, decode_token
from app.modules.auth.exceptions import InvalidAccessToken
from app.modules.auth.service import AuthService
from app.modules.users.dependencies import UserRepoDep
from app.modules.users.models import User


def get_auth_service(
    user_repo: UserRepoDep,
    redis: RedisDep,
) -> AuthService:
    return AuthService(db=user_repo.db, user_repo=user_repo, redis=redis)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    token: TokenDep,
    user_repo: UserRepoDep,
) -> User:
    try:
        payload = decode_token(token, expected_type=TokenType.ACCESS)
    except jwt.PyJWTError:
        raise InvalidAccessToken()

    try:
        user_id = uuid.UUID(payload.sub)
    except ValueError:
        raise InvalidAccessToken()

    user = await user_repo.get_by_id(user_id)
    
    if not user or not user.is_active or not user.is_verified:
        raise InvalidAccessToken()

    

    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]