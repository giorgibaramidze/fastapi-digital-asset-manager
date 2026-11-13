from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    """OAuth2 bearer token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Payload containing a refresh token for rotation or revocation."""

    refresh_token: str = Field(min_length=1)


class MessageResponse(BaseModel):
    """Standard status message response."""

    message: str