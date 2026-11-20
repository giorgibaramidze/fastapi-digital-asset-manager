import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from app.core.enums import AssetType
from app.modules.assets.dependencies import AssetServiceDep
from app.modules.assets.schemas import AssetUploadResponse
from app.modules.auth.dependencies import CurrentUserDep

router = APIRouter(tags=["Assets"])


@router.post(
    "/projects/{project_id}/assets",
    response_model=AssetUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_asset(
    project_id: uuid.UUID,
    asset_type: Annotated[AssetType, Form()],
    file: Annotated[UploadFile, File()],
    current_user: CurrentUserDep,
    service: AssetServiceDep,
) -> AssetUploadResponse:
    """Upload an asset to a project (processed asynchronously via Celery)."""
    return await service.upload_asset(
        project_id=project_id,
        asset_type=asset_type,
        file=file,
        owner_id=current_user.id,
    )
