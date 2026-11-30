import base64
import logging
import uuid

from fastapi import HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from app.core.enums import AssetType, ImageFormat
from app.managers.minio import MinIOManager
from app.managers.mongo import MongoManager
from app.managers.redis import RedisManager
from app.modules.agencies.repository import AgencyRepository
from app.modules.assets.schemas import (
    AssetDeleteResponse,
    AssetDownloadResponse,
    AssetRead,
    AssetUploadResponse,
    AssetUploadValidation,
)
from app.modules.projects.repository import ProjectRepository
from app.tasks.assets import delete_asset_task, upload_asset_task

logger = logging.getLogger(__name__)


class AssetService:
    """Business logic for asset operations."""

    def __init__(
        self,
        project_repo: ProjectRepository,
        agency_repo: AgencyRepository,
        redis: RedisManager,
        mongo: MongoManager,
        minio: MinIOManager,
    ) -> None:
        self.project_repo = project_repo
        self.agency_repo = agency_repo
        self.redis = redis
        self.mongo = mongo
        self.minio = minio

    async def upload_asset(
        self,
        project_id: uuid.UUID,
        asset_type: AssetType,
        file: UploadFile,
        owner_id: uuid.UUID,
    ) -> AssetUploadResponse:
        """Verify project ownership, validate file, and enqueue upload task."""
        project = await self.project_repo.get_by_id_and_owner(project_id, owner_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        raw_bytes = await file.read()

        try:
            validated = AssetUploadValidation(
                asset_type=asset_type,
                filename=file.filename or "",
                content_type=file.content_type or "",
                size_bytes=len(raw_bytes),
            )
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=exc.errors(include_context=False),
            )

        asset_id = await self.redis.next_asset_id()
        file_b64 = base64.b64encode(raw_bytes).decode("ascii")

        upload_asset_task.delay(
            asset_type=validated.asset_type.value,
            asset_id=asset_id,
            agency_id=str(project.agency_id),
            project_id=str(project.id),
            filename=validated.filename,
            content_type=validated.content_type,
            file_b64=file_b64,
        )

        logger.info(
            "Queued asset upload: asset_id=%s type=%s project_id=%s file=%s",
            asset_id,
            validated.asset_type.value,
            project.id,
            validated.filename,
        )

        return AssetUploadResponse(
            asset_id=asset_id,
            asset_type=validated.asset_type,
            agency_id=project.agency_id,
            project_id=project.id,
            filename=validated.filename,
        )

    async def get_download_url(
        self,
        project_id: uuid.UUID,
        asset_type: AssetType,
        asset_id: int,
        asset_format: ImageFormat,
        owner_id: uuid.UUID,
        expires_seconds: int = 3600,
    ) -> AssetDownloadResponse:
        """Verify ownership and return a temporary MinIO download URL."""
        project = await self.project_repo.get_by_id_and_owner(project_id, owner_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        doc = await run_in_threadpool(self.mongo.get, asset_type, asset_id)
        if not doc or doc.get("project_id") != str(project.id):
            logger.warning(
                "Asset not found: asset_id=%s type=%s project_id=%s",
                asset_id,
                asset_type.value,
                project.id,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Asset not found.",
            )

        if asset_format.value not in doc.get("formats", []):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Format '{asset_format.value}' is not available for this asset.",
            )

        object_name = (
            f"{project.agency_id}/{project.id}/{asset_id}/{asset_format.value}"
        )
        if not await run_in_threadpool(self.minio.exists, asset_type, object_name):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Asset file not found in storage.",
            )

        url = await run_in_threadpool(
            self.minio.get, asset_type, object_name, expires_seconds
        )
        logger.info(
            "Generated download URL: asset_id=%s type=%s format=%s expires=%ss",
            asset_id,
            asset_type.value,
            asset_format.value,
            expires_seconds,
        )
        return AssetDownloadResponse(
            asset_id=asset_id,
            asset_type=asset_type,
            format=asset_format.value,
            download_url=url,
            expires_in_seconds=expires_seconds,
        )

    async def list_by_project(
        self,
        project_id: uuid.UUID,
        owner_id: uuid.UUID,
        asset_type: AssetType | None = None,
    ) -> list[AssetRead]:
        """List all assets belonging to an owned project."""
        project = await self.project_repo.get_by_id_and_owner(project_id, owner_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )
        target_types = [asset_type] if asset_type else list(AssetType)
        assets: list[AssetRead] = []
        for current_type in target_types:
            docs = await run_in_threadpool(
                self.mongo.list_by_filter,
                current_type,
                {"project_id": str(project.id)},
            )
            for doc in docs:
                assets.append(AssetRead(asset_type=current_type, **doc))
        logger.info(
            "Listed project assets: project_id=%s count=%s",
            project.id,
            len(assets),
        )
        return assets

    async def list_by_agency(
        self,
        agency_id: uuid.UUID,
        owner_id: uuid.UUID,
        asset_type: AssetType | None = None,
    ) -> list[AssetRead]:
        """List all assets belonging to an owned agency."""
        agency = await self.agency_repo.get_by_id_and_owner(agency_id, owner_id)
        if not agency:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Agency not found.",
            )

        target_types = [asset_type] if asset_type else list(AssetType)
        assets: list[AssetRead] = []

        for current_type in target_types:
            docs = await run_in_threadpool(
                self.mongo.list_by_filter,
                current_type,
                {"agency_id": str(agency.id)},
            )
            for doc in docs:
                assets.append(AssetRead(asset_type=current_type, **doc))

        logger.info(
            "Listed agency assets: agency_id=%s count=%s",
            agency.id,
            len(assets),
        )
        return assets

    async def delete_asset(
        self,
        project_id: uuid.UUID,
        asset_type: AssetType,
        asset_id: int,
        owner_id: uuid.UUID,
    ) -> AssetDeleteResponse:
        project = await self.project_repo.get_by_id_and_owner(project_id, owner_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )
        doc = await run_in_threadpool(self.mongo.get, asset_type, asset_id)
        
        # Ensure the asset actually belongs to this project (asset_id is global)
        if not doc or doc.get("project_id") != str(project.id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Asset not found.",
            )
        delete_asset_task.delay(
            asset_type=asset_type.value,
            asset_id=asset_id,
            agency_id=str(project.agency_id),
            project_id=str(project.id),
        )
        logger.info(
            "Queued asset deletion: asset_id=%s type=%s project_id=%s",
            asset_id,
            asset_type.value,
            project.id,
        )
        return AssetDeleteResponse(asset_id=asset_id, asset_type=asset_type)
