import io
from collections.abc import Callable
from datetime import timedelta

from minio import Minio
from minio.deleteobjects import DeleteObject
from minio.error import S3Error

from app.core.config import settings
from app.core.enums import AssetType, ImageFormat
from app.managers.image_processor import ImageProcessor


class MinIOManager:
    """Thin wrapper around a MinIO S3 client."""

    IMAGE_TRANSFORMS: dict[ImageFormat, Callable[[bytes], bytes]] = {
        ImageFormat.BASE: ImageProcessor.base,
        ImageFormat.VERTICAL: ImageProcessor.vertical,
        ImageFormat.LANDSCAPE: ImageProcessor.landscape,
        ImageFormat.SQUARE: ImageProcessor.square,
        ImageFormat.PORTRAIT: ImageProcessor.portrait,
    }

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        secure: bool = False,
        public_endpoint: str | None = None,
    ) -> None:
        """Store MinIO connection settings; call connect() before storage calls."""
        self._endpoint = endpoint
        self._public_endpoint = public_endpoint or endpoint
        self._access_key = access_key
        self._secret_key = secret_key
        self._secure = secure
        self._client: Minio | None = None
        self._public_client: Minio | None = None

    def connect(self) -> None:
        """Build the MinIO client and ensure one bucket exists per asset type."""
        if not self._client:
            client = Minio(
                endpoint=self._endpoint,
                access_key=self._access_key,
                secret_key=self._secret_key,
                secure=self._secure,
            )
            for asset_type in AssetType:
                if not client.bucket_exists(asset_type.value):
                    client.make_bucket(asset_type.value)
            self._client = client

            self._public_client = Minio(
                endpoint=self._public_endpoint,
                access_key=self._access_key,
                secret_key=self._secret_key,
                secure=self._secure,
                region="us-east-1",
            )

    def disconnect(self) -> None:
        """Release the MinIO client reference."""
        self._client = None
        self._public_client = None

    def _get_client(self) -> Minio:
        if not self._client:
            raise RuntimeError("MinIOManager is not connected. Call connect() first.")
        return self._client

    def _put_bytes(
        self,
        bucket_name: str,
        object_name: str,
        data: bytes,
        content_type: str,
    ) -> None:
        """Upload raw bytes to MinIO using an in-memory stream."""
        self._get_client().put_object(
            bucket_name=bucket_name,
            object_name=object_name,
            data=io.BytesIO(data),
            length=len(data),
            content_type=content_type,
        )

    def insert(
        self,
        asset_type: AssetType,
        object_prefix: str,
        data: bytes,
        content_type: str,
    ) -> list[str]:
        """Store an asset (generating all variants for images) and return format names."""
        bucket = asset_type.value
        if asset_type == AssetType.IMAGES:
            stored_formats: list[str] = []
            for fmt, transform in self.IMAGE_TRANSFORMS.items():
                variant_bytes = transform(data)
                object_name = f"{object_prefix}/{fmt.value}"
                self._put_bytes(bucket, object_name, variant_bytes, content_type)
                stored_formats.append(fmt.value)
            return stored_formats
        object_name = f"{object_prefix}/{ImageFormat.BASE.value}"
        self._put_bytes(bucket, object_name, data, content_type)
        return [ImageFormat.BASE.value]

    def get(
        self,
        asset_type: AssetType,
        object_name: str,
        expires_seconds: int = 3600,
    ) -> str:
        """Generate a time-limited pre-signed download URL reachable by the client."""
        if not self._public_client:
            raise RuntimeError("MinIOManager is not connected. Call connect() first.")
        return self._public_client.presigned_get_object(
            bucket_name=asset_type.value,
            object_name=object_name,
            expires=timedelta(seconds=expires_seconds),
        )

    def exists(self, asset_type: AssetType, object_name: str) -> bool:
        """Return True if the object exists in MinIO."""
        try:
            self._get_client().stat_object(asset_type.value, object_name)
            return True
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                return False
            raise

    def delete(self, asset_type: AssetType, prefix: str) -> int:
        client = self._get_client()
        bucket = asset_type.value
        # Trailing slash prevents prefix collision (e.g. "1" matching "10/base")
        normalized_prefix = prefix if prefix.endswith("/") else f"{prefix}/"
        objects = list(
            client.list_objects(bucket, prefix=normalized_prefix, recursive=True)
        )
        if not objects:
            return 0
        delete_list = [
            DeleteObject(obj.object_name)
            for obj in objects
            if obj.object_name is not None
        ]
        # remove_objects is a lazy generator; consuming it actually executes the delete
        errors = list(client.remove_objects(bucket, delete_list))
        if errors:
            raise RuntimeError(f"Failed to delete MinIO objects: {errors}")
        return len(delete_list)


minio_manager = MinIOManager(
    endpoint=settings.MINIO_ENDPOINT,
    access_key=settings.MINIO_ROOT_USER,
    secret_key=settings.MINIO_ROOT_PASSWORD,
    secure=settings.MINIO_SECURE,
    public_endpoint=settings.MINIO_PUBLIC_ENDPOINT,
)
