import base64
import logging

from app.core.celery_app import celery_app
from app.core.enums import AssetType
from app.managers.minio import minio_manager
from app.managers.mongo import mongo_manager

logger = logging.getLogger(__name__)

RETRY_KWARGS = {
    "autoretry_for": (Exception,),
    "retry_backoff": True,
    "retry_jitter": True,
    "max_retries": 3,
}


@celery_app.task(name="assets.upload", **RETRY_KWARGS)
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


@celery_app.task(name="assets.delete", **RETRY_KWARGS)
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


@celery_app.task(name="assets.bulk_delete", **RETRY_KWARGS)
def bulk_delete_assets_task(
    agency_id: str,
    project_id: str | None = None,
) -> dict[str, int]:
    mongo_filter: dict[str, str] = {"agency_id": agency_id}
    minio_prefix = f"{agency_id}/"
    if project_id is not None:
        mongo_filter["project_id"] = project_id
        minio_prefix = f"{agency_id}/{project_id}/"
    deleted_docs = 0
    deleted_objects = 0
    for asset_type in AssetType:
        # Delete metadata first so deleted assets disappear immediately from API queries
        deleted_docs += mongo_manager.delete_many(asset_type, mongo_filter)
        deleted_objects += minio_manager.delete(asset_type, minio_prefix)
    logger.info(
        "Bulk delete completed: prefix=%s mongo_docs=%s minio_objects=%s",
        minio_prefix,
        deleted_docs,
        deleted_objects,
    )
    return {
        "mongo_docs_deleted": deleted_docs,
        "minio_objects_deleted": deleted_objects,
    }
