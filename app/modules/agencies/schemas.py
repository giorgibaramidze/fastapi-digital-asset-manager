import uuid

from app.core.schemas import BaseReadSchema, NamedSchema


class AgencyCreate(NamedSchema):
    """Inherits: name, description."""


class AgencyRead(BaseReadSchema, NamedSchema):
    """Inherits: id, created_at, updated_at + name, description."""

    owner_id: uuid.UUID
