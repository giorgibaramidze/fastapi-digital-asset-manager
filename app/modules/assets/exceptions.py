from fastapi import status

from app.core.exceptions import AppException


class AssetNotFound(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "ASSET_NOT_FOUND"
    detail = "Asset not found."


class AssetFormatNotAvailable(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "ASSET_FORMAT_NOT_AVAILABLE"
    detail = "Requested format is not available for this asset."


class AssetFileTooLarge(AppException):
    status_code = status.HTTP_413_CONTENT_TOO_LARGE
    error_code = "ASSET_FILE_TOO_LARGE"
    detail = "Uploaded file exceeds maximum allowed size."