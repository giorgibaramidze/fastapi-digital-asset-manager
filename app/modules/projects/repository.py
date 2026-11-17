import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agencies.models import Agency
from app.modules.projects.models import Project


class ProjectRepository:
    """Database operations for Project records without transaction commits."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, project: Project) -> Project:
        """Stage a new project in the current session."""
        self.db.add(project)
        await self.db.flush()
        return project

    async def get_by_name_and_agency(
        self,
        name: str,
        agency_id: uuid.UUID,
    ) -> Project | None:
        """Fetch a project by exact name within a specific agency."""
        result = await self.db.execute(
            select(Project).where(
                Project.name == name,
                Project.agency_id == agency_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id_and_owner(
        self,
        project_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> Project | None:
        """Fetch a project only if its parent agency belongs to the given owner."""
        result = await self.db.execute(
            select(Project)
            .join(Agency, Project.agency_id == Agency.id)
            .where(
                Project.id == project_id,
                Agency.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    async def delete(self, project: Project) -> None:
        """Stage deletion of a project."""
        await self.db.delete(project)
        await self.db.flush()


    async def list_by_agency(self, agency_id: uuid.UUID) -> list[Project]:
        """List all projects belonging to an agency, newest first."""
        result = await self.db.execute(
            select(Project)
            .where(Project.agency_id == agency_id)
            .order_by(Project.created_at.desc())
        )
        return list(result.scalars().all())
