from typing import TYPE_CHECKING

from sqlalchemy import String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.modules.agencies.models import Agency


class User(TimestampMixin, Base):
    """User account model for authentication and ownership."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    first_name: Mapped[str | None] = mapped_column(
        String(60),
        nullable=True,
    )
    last_name: Mapped[str | None] = mapped_column(
        String(60),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
    )
    is_verified: Mapped[bool] = mapped_column(
        default=False,
        server_default=false(),
        nullable=False,
    )

    agencies: Mapped[list["Agency"]] = relationship(
        "Agency",
        back_populates="owner",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )