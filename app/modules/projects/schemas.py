import uuid

from app.core.schemas import BaseReadSchema, NamedSchema


class ProjectCreate(NamedSchema):
    """Inherits: name, description."""


class ProjectRead(BaseReadSchema, NamedSchema):
    """Inherits: id, created_at, updated_at + name, description."""

    agency_id: uuid.UUID
