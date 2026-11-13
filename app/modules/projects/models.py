import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.modules.agencies.models import Agency


class Project(TimestampMixin, Base):
    """Project belonging to a client agency."""

    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("agency_id", "name", name="uq_projects_agency_id_name"),
    )

    name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    agency_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    agency: Mapped["Agency"] = relationship(
        "Agency",
        back_populates="projects",
    )