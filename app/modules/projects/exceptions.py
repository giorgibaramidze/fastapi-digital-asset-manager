from fastapi import status

from app.core.exceptions import AppException


class ProjectAlreadyExists(AppException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "PROJECT_ALREADY_EXISTS"
    detail = "A project with this name already exists in this agency."


class ProjectNotFound(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "PROJECT_NOT_FOUND"
    detail = "Project not found."