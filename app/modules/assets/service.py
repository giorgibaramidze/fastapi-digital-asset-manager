import base64
import logging
import uuid

from fastapi import HTTPException, UploadFile, status
from pydantic import ValidationError

from app.core.enums import AssetType
from app.managers.redis import RedisManager
from app.modules.assets.schemas import AssetUploadResponse, AssetUploadValidation
from app.modules.projects.repository import ProjectRepository
from app.tasks.assets import upload_asset_task

logger = logging.getLogger(__name__)


class AssetService:
    """Business logic for asset operations."""

    def __init__(
        self,
        project_repo: ProjectRepository,
        redis: RedisManager,
    ) -> None:
        self.project_repo = project_repo
        self.redis = redis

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
