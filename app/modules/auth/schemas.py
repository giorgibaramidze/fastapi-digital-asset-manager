from pydantic import BaseModel, Field

from app.modules.users.schemas import NormalizedEmail


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class VerifyEmailRequest(BaseModel):
    email: NormalizedEmail
    code: str = Field(pattern=r"^\d{6}$")


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class MessageResponse(BaseModel):
    message: str


class ResendVerificationRequest(BaseModel):
    email: NormalizedEmail
