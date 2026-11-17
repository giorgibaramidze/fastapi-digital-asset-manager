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


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> None:
    """Delete a project by ID."""
    await service.delete_project(project_id, owner_id=current_user.id)


@router.get(
    "/agencies/{agency_id}/projects",
    response_model=list[ProjectRead],
)
async def list_projects(
    agency_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> list[Project]:
    """List all projects belonging to an owned agency."""
    return await service.list_projects(agency_id, owner_id=current_user.id)


@router.get("/projects/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> Project:
    """Get a specific project by ID."""
    return await service.get_project(project_id, owner_id=current_user.id)
