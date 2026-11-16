import uuid

from fastapi import APIRouter, status

from app.modules.agencies.dependencies import AgencyServiceDep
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


@router.delete("/{agency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agency(
    agency_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: AgencyServiceDep,
) -> None:
    """Delete an agency and all of its projects."""
    await service.delete_agency(agency_id, owner_id=current_user.id)


@router.get("", response_model=list[AgencyRead])
async def list_agencies(
    current_user: CurrentUserDep,
    service: AgencyServiceDep,
) -> list[Agency]:
    """List all agencies owned by the authenticated user."""
    return await service.list_agencies(owner_id=current_user.id)


@router.get("/{agency_id}", response_model=AgencyRead)
async def get_agency(
    agency_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: AgencyServiceDep,
) -> Agency:
    """Get a specific agency by ID."""
    return await service.get_agency(agency_id, owner_id=current_user.id)
