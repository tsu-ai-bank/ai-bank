from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base

if TYPE_CHECKING:
    from src.models.faculty import Faculty
    from src.models.moderator import Moderator
    from src.models.raw_document import RawDocument


class ProjectPassport(Base):
    __tablename__ = "project_passports"

    __table_args__ = (
        UniqueConstraint(
            "raw_document_id",
            "faculty_id",
            name="uq_project_passports_document_faculty",
        ),
        CheckConstraint(
            "moderation_status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="chk_project_passports_moderation_status",
        ),
        CheckConstraint(
            "recommended_course BETWEEN 1 AND 4",
            name="chk_project_passports_recommended_course",
        ),
        Index("idx_project_passports_faculty_id", "faculty_id"),
        Index(
            "idx_project_passports_moderated_by_id",
            "moderated_by_id",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    raw_document_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("raw_documents.id", ondelete="RESTRICT"),
        nullable=False,
    )

    faculty_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculties.id", ondelete="RESTRICT"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(Text, nullable=False)

    recommended_course: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    passport_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    moderation_status: Mapped[str] = mapped_column(
        String(16),
        server_default="PENDING",
        nullable=False,
    )

    moderated_by_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("moderators.id", ondelete="RESTRICT"),
        nullable=True,
    )

    moderated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    raw_document: Mapped[RawDocument] = relationship(
        back_populates="project_passports",
        lazy="raise",
    )

    faculty: Mapped[Faculty] = relationship(
        back_populates="project_passports",
        lazy="raise",
    )

    moderator: Mapped[Moderator | None] = relationship(
        back_populates="reviewed_passports",
        lazy="raise",
    )
