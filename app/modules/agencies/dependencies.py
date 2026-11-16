from typing import Annotated

from fastapi import Depends

from app.db.session import DBSessionDep
from app.modules.agencies.repository import AgencyRepository
from app.modules.agencies.service import AgencyService


def get_agency_repository(db: DBSessionDep) -> AgencyRepository:
    """Provide AgencyRepository bound to the current DB session."""
    return AgencyRepository(db)


AgencyRepoDep = Annotated[AgencyRepository, Depends(get_agency_repository)]


def get_agency_service(agency_repo: AgencyRepoDep) -> AgencyService:
    """Provide AgencyService wired with the same DB session and repository."""
    return AgencyService(db=agency_repo.db, agency_repo=agency_repo)


AgencyServiceDep = Annotated[AgencyService, Depends(get_agency_service)]
