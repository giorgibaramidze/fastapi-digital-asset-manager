from minio import Minio

from app.core.config import settings
from app.core.enums import AssetType


class MinIOManager:
    """Thin wrapper around a MinIO S3 client."""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        secure: bool = False,
    ) -> None:
        """Store MinIO connection settings; call connect() before storage calls."""
        self._endpoint = endpoint
        self._access_key = access_key
        self._secret_key = secret_key
        self._secure = secure
        self._client: Minio | None = None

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

    def disconnect(self) -> None:
        """Release the MinIO client reference."""
        self._client = None

    def _get_client(self) -> Minio:
        if not self._client:
            raise RuntimeError("MinIOManager is not connected. Call connect() first.")
        return self._client


minio_manager = MinIOManager(
    endpoint=settings.MINIO_ENDPOINT,
    access_key=settings.MINIO_ROOT_USER,
    secret_key=settings.MINIO_ROOT_PASSWORD,
    secure=settings.MINIO_SECURE,
)