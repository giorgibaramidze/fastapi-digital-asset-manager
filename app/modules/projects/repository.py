import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
