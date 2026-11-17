from enum import StrEnum


class AssetType(StrEnum):
    """Supported asset categories (used for MinIO buckets and Mongo collections)."""

    IMAGES = "images"
    VIDEOS = "videos"
    AUDIO = "audio"
    LOGOS = "logos"


class ImageFormat(StrEnum):
    """Automatically generated image variants."""

    BASE = "base"
    VERTICAL = "vertical"
    LANDSCAPE = "landscape"
    SQUARE = "square"
    PORTRAIT = "portrait"