from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agencies.models import Agency


class AgencyRepository:
    """Database operations for Agency records"""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, agency: Agency) -> Agency:
        """Stage a new agency in the current session."""
        self.db.add(agency)
        await self.db.flush()
        return agency
