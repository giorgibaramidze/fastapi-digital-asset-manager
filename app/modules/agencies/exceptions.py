from fastapi import status

from app.core.exceptions import AppException


class AgencyAlreadyExists(AppException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "AGENCY_ALREADY_EXISTS"
    detail = "An agency with this name already exists."


class AgencyNotFound(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "AGENCY_NOT_FOUND"
    detail = "Agency not found."