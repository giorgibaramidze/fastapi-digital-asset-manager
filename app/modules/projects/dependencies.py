from typing import Annotated

from app.modules.projects.service import ProjectService
from fastapi import Depends

from app.db.session import DBSessionDep
from app.modules.agencies.dependencies import AgencyRepoDep
from app.modules.projects.repository import ProjectRepository


def get_project_repository(db: DBSessionDep) -> ProjectRepository:
    """Provide ProjectRepository bound to the current DB session."""
    return ProjectRepository(db)


ProjectRepoDep = Annotated[ProjectRepository, Depends(get_project_repository)]


def get_project_service(
    project_repo: ProjectRepoDep,
    agency_repo: AgencyRepoDep,
) -> ProjectService:
    """Provide ProjectService wired with shared DB session and repositories."""
    return ProjectService(
        db=project_repo.db,
        project_repo=project_repo,
        agency_repo=agency_repo,
    )


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]
