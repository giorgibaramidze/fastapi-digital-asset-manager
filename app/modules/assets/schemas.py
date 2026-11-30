import uuid

from pydantic import BaseModel, Field, model_validator

from app.core.enums import AssetType

ALLOWED_CONTENT_TYPES: dict[AssetType, set[str]] = {
    AssetType.IMAGES: {"image/jpeg", "image/png", "image/webp", "image/gif"},
    AssetType.LOGOS: {"image/png", "image/svg+xml", "image/webp", "image/jpeg"},
    AssetType.VIDEOS: {"video/mp4", "video/mpeg", "video/quicktime", "video/webm"},
    AssetType.AUDIO: {
        "audio/mpeg",
        "audio/wav",
        "audio/ogg",
        "audio/mp4",
        "audio/aac",
        "audio/flac",
    },
}


class AssetBaseSchema(BaseModel):
    """Shared asset fields reused across upload and read responses."""

    asset_id: int
    asset_type: AssetType
    agency_id: uuid.UUID
    project_id: uuid.UUID
    filename: str


class AssetUploadValidation(BaseModel):
    """Validates uploaded file metadata before queuing a background task."""

    asset_type: AssetType
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1)
    size_bytes: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_content_type_matches_asset_type(self) -> "AssetUploadValidation":
        normalized = self.content_type.split(";")[0].strip().lower()
        allowed = ALLOWED_CONTENT_TYPES[self.asset_type]
        if normalized not in allowed:
            raise ValueError(
                f"Content type '{normalized}' is not valid for '{self.asset_type.value}'."
            )
        self.content_type = normalized
        return self


class AssetUploadResponse(AssetBaseSchema):
    status: str = "processing"


class AssetDownloadResponse(BaseModel):
    """Temporary pre-signed download URL response for an asset format."""

    asset_id: int
    asset_type: AssetType
    format: str
    download_url: str
    expires_in_seconds: int


class AssetRead(AssetBaseSchema):
    content_type: str
    formats: list[str]


class AssetDeleteResponse(BaseModel):
    asset_id: int
    asset_type: AssetType
    status: str = "deleting"
