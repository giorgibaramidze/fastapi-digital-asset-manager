from app.modules.agencies.dependencies import AgencyServiceDep
from fastapi import APIRouter, status

from app.modules.agencies.models import Agency
from app.modules.agencies.schemas import AgencyCreate, AgencyRead
from app.modules.auth.dependencies import CurrentUserDep

router = APIRouter(prefix="/agencies", tags=["Agencies"])


@router.post("", response_model=AgencyRead, status_code=status.HTTP_201_CREATED)
async def create_agency(
    payload: AgencyCreate,
    current_user: CurrentUserDep,
    service: AgencyServiceDep,
) -> Agency:
    """Create a new client agency for the authenticated user."""
    return await service.create_agency(payload, owner_id=current_user.id)
