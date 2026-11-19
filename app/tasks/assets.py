import base64

from app.core.celery_app import celery_app
from app.core.enums import AssetType
from app.managers.minio import minio_manager
from app.managers.mongo import mongo_manager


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

    formats = minio_manager.insert(
        asset_type=asset_enum,
        object_prefix=object_prefix,
        data=raw_bytes,
        content_type=content_type,
    )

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
