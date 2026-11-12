"""Central registry importing all ORM models for Alembic discovery."""

from app.db.base import Base
from app.modules.users.models import User

__all__ = ["Base", "User"]