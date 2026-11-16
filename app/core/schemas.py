import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NamedSchema(BaseModel):
    """Shared name and description fields (used by both Create and Read)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)


class BaseReadSchema(BaseModel):
    """Shared database ID and timestamps (used by Read responses)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime