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
