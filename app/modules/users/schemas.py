import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    model_validator,
)

NormalizedEmail = Annotated[EmailStr, AfterValidator(lambda v: v.strip().lower())]


class PasswordConfirmMixin(BaseModel):
    """Mixin enforcing password and confirmation match."""

    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> Self:
        """Ensure password and confirm_password are identical."""
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class UserBase(BaseModel):
    """Shared user attributes."""

    email: NormalizedEmail
    first_name: str | None = Field(default=None, max_length=60)
    last_name: str | None = Field(default=None, max_length=60)


class UserCreate(PasswordConfirmMixin, UserBase):
    """Schema for user registration."""


class UserRead(UserBase):
    """Public representation of a user without sensitive data."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime
