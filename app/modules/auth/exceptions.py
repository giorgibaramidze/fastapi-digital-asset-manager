from typing import ClassVar

from fastapi import status

from app.core.exceptions import AppException


class EmailAlreadyRegistered(AppException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "EMAIL_ALREADY_REGISTERED"
    detail = "Email is already registered."


class InvalidCredentials(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_CREDENTIALS"
    detail = "Invalid email or password."
    headers: ClassVar[dict[str, str]] = {"WWW-Authenticate": "Bearer"}


class InactiveAccount(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "INACTIVE_ACCOUNT"
    detail = "User account is inactive."


class InvalidAccessToken(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_ACCESS_TOKEN"
    detail = "Could not validate credentials."
    headers: ClassVar[dict[str, str]] = {"WWW-Authenticate": "Bearer"}


class InvalidRefreshToken(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "INVALID_REFRESH_TOKEN"
    detail = "Invalid or expired refresh token."


class RefreshTokenRevoked(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "REFRESH_TOKEN_REVOKED"
    detail = "Refresh token has been revoked."