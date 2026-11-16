import uuid

from fastapi import APIRouter, status

from app.modules.auth.dependencies import CurrentUserDep
from app.modules.projects.dependencies import ProjectServiceDep
from app.modules.projects.models import Project
from app.modules.projects.schemas import ProjectCreate, ProjectRead

router = APIRouter(tags=["Projects"])


@router.post(
    "/agencies/{agency_id}/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_project(
    agency_id: uuid.UUID,
    payload: ProjectCreate,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> Project:
    """Create a new project under an owned agency."""
    return await service.create_project(agency_id, payload, owner_id=current_user.id)