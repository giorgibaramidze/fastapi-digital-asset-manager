from fastapi import APIRouter, status

from app.modules.auth.dependencies import AuthServiceDep
from app.modules.users.schemas import UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, service: AuthServiceDep) -> UserRead:
    """Register a new user account."""
    return await service.register(payload)
