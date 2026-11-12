from typing import Annotated

from app.core.dependencies import RedisDep
from app.modules.auth.service import AuthService
from fastapi import Depends

from app.db.session import DBSessionDep
from app.modules.users.dependencies import UserRepoDep


def get_auth_service(
    db: DBSessionDep,
    user_repo: UserRepoDep,
    redis: RedisDep,
) -> AuthService:
    """Provide an AuthService with injected session, repository, and Redis."""
    return AuthService(db=db, user_repo=user_repo, redis=redis)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]