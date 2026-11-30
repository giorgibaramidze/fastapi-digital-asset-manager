import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agencies.repository import AgencyRepository
from app.modules.projects.models import Project
from app.modules.projects.repository import ProjectRepository
from app.modules.projects.schemas import ProjectCreate
from app.tasks.assets import bulk_delete_assets_task


class ProjectService:
    def __init__(
        self,
        db: AsyncSession,
        project_repo: ProjectRepository,
        agency_repo: AgencyRepository,
    ) -> None:
        self.db = db
        self.project_repo = project_repo
        self.agency_repo = agency_repo

    async def _ensure_owned_agency(
        self,
        agency_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> None:
        agency = await self.agency_repo.get_by_id_and_owner(agency_id, owner_id)
        if not agency:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agency not found.",
            )

    async def create_project(
        self,
        agency_id: uuid.UUID,
        payload: ProjectCreate,
        owner_id: uuid.UUID,
    ) -> Project:
        await self._ensure_owned_agency(agency_id, owner_id)
        existing = await self.project_repo.get_by_name_and_agency(
            payload.name, agency_id
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A project with this name already exists in this agency.",
            )
        project = Project(
            name=payload.name,
            description=payload.description,
            agency_id=agency_id,
        )

        try:
            await self.project_repo.create(project)
            await self.db.commit()
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A project with this name already exists in this agency.",
            )
        return project

    async def get_project(
        self,
        project_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> Project:
        """Fetch a project owned by the current user or raise 404."""
        project = await self.project_repo.get_by_id_and_owner(project_id, owner_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )
        return project

    async def delete_project(
        self,
        project_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> None:
        project = await self.get_project(project_id, owner_id)
        agency_id = project.agency_id
        await self.project_repo.delete(project)
        await self.db.commit()
        # Enqueue cleanup only after commit succeeds so files aren't lost on rollback
        bulk_delete_assets_task.delay(
            agency_id=str(agency_id),
            project_id=str(project_id),
        )

    async def list_projects(
        self,
        agency_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> list[Project]:
        await self._ensure_owned_agency(agency_id, owner_id)
        return await self.project_repo.list_by_agency(agency_id)
