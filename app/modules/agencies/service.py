import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agencies.models import Agency
from app.modules.agencies.repository import AgencyRepository
from app.modules.agencies.schemas import AgencyCreate
from app.tasks.assets import bulk_delete_assets_task


class AgencyService:

    def __init__(self, db: AsyncSession, agency_repo: AgencyRepository) -> None:
        self.db = db
        self.agency_repo = agency_repo

    async def create_agency(
        self,
        payload: AgencyCreate,
        owner_id: uuid.UUID,
    ) -> Agency:
        existing = await self.agency_repo.get_by_name_and_owner(payload.name, owner_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An agency with this name already exists.",
            )
        agency = Agency(
            name=payload.name,
            description=payload.description,
            owner_id=owner_id,
        )
        try:
            await self.agency_repo.create(agency)
            await self.db.commit()
        except IntegrityError:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An agency with this name already exists.",
            )
        return agency

    async def list_agencies(self, owner_id: uuid.UUID) -> list[Agency]:
        return await self.agency_repo.list_by_owner(owner_id)

    async def get_agency(
        self,
        agency_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> Agency:
        agency = await self.agency_repo.get_by_id_and_owner(agency_id, owner_id)
        if not agency:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agency not found.",
            )
        return agency

    async def delete_agency(
        self,
        agency_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> None:
        agency = await self.get_agency(agency_id, owner_id)
        await self.agency_repo.delete(agency)
        await self.db.commit()
        bulk_delete_assets_task.delay(agency_id=str(agency_id))
