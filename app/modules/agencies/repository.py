import uuid

from sqlalchemy import select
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


    async def get_by_name_and_owner(
        self,
        name: str,
        owner_id: uuid.UUID,
    ) -> Agency | None:
        """Fetch an agency by name for the given owner."""
        result = await self.db.execute(
            select(Agency).where(
                Agency.name == name,
                Agency.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()


    async def get_by_id_and_owner(
        self,
        agency_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> Agency | None:
        """Fetch an agency only if it belongs to the given owner."""
        result = await self.db.execute(
            select(Agency).where(
                Agency.id == agency_id,
                Agency.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_owner(self, owner_id: uuid.UUID) -> list[Agency]:
        """List all agencies owned by a user, newest first."""
        stmt = (
            select(Agency)
            .where(Agency.owner_id == owner_id)
            .order_by(Agency.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())


    async def delete(self, agency: Agency) -> None:
        """Stage deletion of an agency (projects cascade in PostgreSQL)."""
        await self.db.delete(agency)
        await self.db.flush()