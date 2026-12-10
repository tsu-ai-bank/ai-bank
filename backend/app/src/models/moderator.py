from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base

if TYPE_CHECKING:
    from src.models.faculty import Faculty
    from src.models.project_passport import ProjectPassport


class Moderator(Base):
    __tablename__ = "moderators"

    __table_args__ = (Index("idx_moderators_faculty_id", "faculty_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    faculty_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculties.id", ondelete="RESTRICT"),
        nullable=False,
    )

    login: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)

    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)

    tsu_user_id: Mapped[str | None] = mapped_column(
        Text,
        unique=True,
        nullable=True,
    )

    role: Mapped[str] = mapped_column(String(32), nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        server_default=true(),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    faculty: Mapped[Faculty] = relationship(
        back_populates="moderators",
        lazy="raise",
    )

    reviewed_passports: Mapped[list[ProjectPassport]] = relationship(
        back_populates="moderator",
        passive_deletes="all",
        lazy="raise",
    )
