import base64
import logging

from app.core.celery_app import celery_app
from app.core.enums import AssetType
from app.managers.minio import minio_manager
from app.managers.mongo import mongo_manager

logger = logging.getLogger(__name__)


@celery_app.task(name="assets.upload")
def upload_asset_task(
    asset_type: str,
    asset_id: int,
    agency_id: str,
    project_id: str,
    filename: str,
    content_type: str,
    file_b64: str,
) -> dict[str, object]:
    """Store file bytes/variants in MinIO and save metadata in MongoDB."""
    asset_enum = AssetType(asset_type)
    object_prefix = f"{agency_id}/{project_id}/{asset_id}"
    raw_bytes = base64.b64decode(file_b64)

    logger.info("Worker started upload: asset_id=%s type=%s", asset_id, asset_type)

    formats = minio_manager.insert(
        asset_type=asset_enum,
        object_prefix=object_prefix,
        data=raw_bytes,
        content_type=content_type,
    )

    logger.info("Stored in MinIO: asset_id=%s formats=%s", asset_id, formats)

    return mongo_manager.insert(
        asset_type=asset_enum,
        document={
            "asset_id": asset_id,
            "agency_id": agency_id,
            "project_id": project_id,
            "filename": filename,
            "content_type": content_type,
            "formats": formats,
        },
    )


@celery_app.task(name="assets.delete")
def delete_asset_task(
    asset_type: str,
    asset_id: int,
    agency_id: str,
    project_id: str,
) -> dict[str, object]:
    asset_enum = AssetType(asset_type)
    object_prefix = f"{agency_id}/{project_id}/{asset_id}"

    # Delete Mongo metadata first so clients immediately stop seeing the asset
    deleted_doc = mongo_manager.delete(asset_enum, asset_id)
    deleted_objects = minio_manager.delete(asset_enum, object_prefix)
    
    logger.info(
        "Deleted asset: asset_id=%s type=%s mongo_deleted=%s minio_objects=%s",
        asset_id,
        asset_type,
        deleted_doc,
        deleted_objects,
    )
    return {
        "asset_id": asset_id,
        "mongo_deleted": deleted_doc,
        "minio_objects_deleted": deleted_objects,
    }
