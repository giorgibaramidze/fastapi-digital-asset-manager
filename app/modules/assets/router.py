import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile, status

from app.core.enums import AssetType, ImageFormat
from app.modules.assets.dependencies import AssetServiceDep
from app.modules.assets.schemas import (
    AssetDeleteResponse,
    AssetDownloadResponse,
    AssetRead,
    AssetUploadResponse,
)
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


@router.get(
    "/projects/{project_id}/assets/{asset_type}/{asset_id}/download",
    response_model=AssetDownloadResponse,
)
async def download_asset(
    project_id: uuid.UUID,
    asset_type: AssetType,
    asset_id: int,
    current_user: CurrentUserDep,
    service: AssetServiceDep,
    asset_format: Annotated[ImageFormat, Query(alias="format")] = ImageFormat.BASE,
) -> AssetDownloadResponse:
    """Get a temporary pre-signed MinIO download URL for an asset format."""
    return await service.get_download_url(
        project_id=project_id,
        asset_type=asset_type,
        asset_id=asset_id,
        asset_format=asset_format,
        owner_id=current_user.id,
    )


@router.get("/projects/{project_id}/assets", response_model=list[AssetRead])
async def list_project_assets(
    project_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: AssetServiceDep,
    asset_type: Annotated[AssetType | None, Query()] = None,
) -> list[AssetRead]:
    """List all assets belonging to an owned project (optionally filtered by type)."""
    return await service.list_by_project(
        project_id=project_id,
        owner_id=current_user.id,
        asset_type=asset_type,
    )


@router.get("/agencies/{agency_id}/assets", response_model=list[AssetRead])
async def list_agency_assets(
    agency_id: uuid.UUID,
    current_user: CurrentUserDep,
    service: AssetServiceDep,
    asset_type: Annotated[AssetType | None, Query()] = None,
) -> list[AssetRead]:
    """List all assets belonging to an owned agency (optionally filtered by type)."""
    return await service.list_by_agency(
        agency_id=agency_id,
        owner_id=current_user.id,
        asset_type=asset_type,
    )


@router.delete(
    "/projects/{project_id}/assets/{asset_type}/{asset_id}",
    response_model=AssetDeleteResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def delete_asset(
    project_id: uuid.UUID,
    asset_type: AssetType,
    asset_id: int,
    current_user: CurrentUserDep,
    service: AssetServiceDep,
) -> AssetDeleteResponse:
    """Delete an asset from a project (processed asynchronously via Celery)."""
    return await service.delete_asset(
        project_id=project_id,
        asset_type=asset_type,
        asset_id=asset_id,
        owner_id=current_user.id,
    )

  