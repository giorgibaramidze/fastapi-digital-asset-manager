from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.modules.auth.dependencies import AuthServiceDep
from app.modules.auth.schemas import (
    MessageResponse,
    RefreshRequest,
    ResendVerificationRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, service: AuthServiceDep) -> User:
    """Register a new user account."""
    return await service.register(payload)


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: AuthServiceDep,
) -> TokenResponse:
    """Authenticate via OAuth2 password flow and return JWT tokens."""
    return await service.login(email=form_data.username, password=form_data.password)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, service: AuthServiceDep) -> TokenResponse:
    """Exchange a valid refresh token for a new token pair."""
    return await service.refresh(payload.refresh_token)


@router.post("/logout", response_model=MessageResponse)
async def logout(payload: RefreshRequest, service: AuthServiceDep) -> MessageResponse:
    """Revoke the provided refresh token."""
    await service.logout(payload.refresh_token)
    return MessageResponse(message="Logged out successfully.")


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    payload: VerifyEmailRequest,
    service: AuthServiceDep,
) -> MessageResponse:
    """Verify a user's email address using a 6-digit OTP code."""
    await service.verify_email(email=payload.email, code=payload.code)
    return MessageResponse(message="Email verified successfully.")


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(
    payload: ResendVerificationRequest,
    service: AuthServiceDep,
) -> MessageResponse:
    """Send a new 6-digit verification code to an unverified account."""
    await service.resend_verification(email=payload.email)
    return MessageResponse(
        message="If the account exists and is unverified, a verification code has been sent."
    )
