from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.time import utc_now
from src.db.base import Base

if TYPE_CHECKING:
    from src.models.faculty import Faculty
    from src.models.raw_document import RawDocument


class PassportGeneration(Base):
    __tablename__ = "passport_generations"

    __table_args__ = (
        UniqueConstraint(
            "raw_document_id",
            "faculty_id",
            name="uq_passport_generations_document_faculty",
        ),
        CheckConstraint(
            "status IN ('GENERATED', 'ERROR')",
            name="chk_passport_generations_status",
        ),
        CheckConstraint(
            "(status = 'ERROR' AND error IS NOT NULL "
            "AND jsonb_typeof(error) = 'object') "
            "OR (status = 'GENERATED' AND error IS NULL)",
            name="chk_passport_generations_error",
        ),
        Index("idx_passport_generations_faculty_id", "faculty_id"),
        Index("idx_passport_generations_status", "status"),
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

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    error: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    raw_document: Mapped[RawDocument] = relationship(
        back_populates="passport_generations",
        lazy="raise",
    )

    faculty: Mapped[Faculty] = relationship(
        back_populates="passport_generations",
        lazy="raise",
    )
