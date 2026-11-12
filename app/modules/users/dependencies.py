from typing import Annotated

from fastapi import Depends

from app.db.session import DBSessionDep
from app.modules.users.repository import UserRepository


def get_user_repo(db: DBSessionDep) -> UserRepository:
    """Provide a UserRepository bound to the active session."""
    return UserRepository(db)


UserRepoDep = Annotated[UserRepository, Depends(get_user_repo)]