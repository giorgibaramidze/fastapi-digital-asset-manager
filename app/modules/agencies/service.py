import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agencies.models import Agency
from app.modules.agencies.repository import AgencyRepository
from app.modules.agencies.schemas import AgencyCreate


class AgencyService:
    """Business logic for managing client agencies."""
    def __init__(self, db: AsyncSession, agency_repo: AgencyRepository) -> None:
        self.db = db
        self.agency_repo = agency_repo

    async def create_agency(
        self,
        payload: AgencyCreate,
        owner_id: uuid.UUID,
    ) -> Agency:
        """Create and commit a new agency owned by the current user."""
        agency = Agency(
            name=payload.name,
            description=payload.description,
            owner_id=owner_id,
        )
        await self.agency_repo.create(agency)
        await self.db.commit()
        return agency