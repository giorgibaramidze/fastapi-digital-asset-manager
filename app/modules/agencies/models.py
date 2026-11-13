import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.modules.projects.models import Project
    from app.modules.users.models import User


class Agency(TimestampMixin, Base):
    """Client agency owned by a user."""

    __tablename__ = "agencies"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_agencies_owner_id_name"),
    )

    name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    owner: Mapped["User"] = relationship(
        "User",
        back_populates="agencies",
    )
    projects: Mapped[list["Project"]] = relationship(
        "Project",
        back_populates="agency",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )