from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class RawDocument(Base):
    __tablename__ = "raw_documents"

    __table_args__ = (
        CheckConstraint(
            "status IN ('RAW', 'REJECTED', 'CANDIDATE', 'GENERATED', 'APPROVED')",
            name="ck_raw_documents_status",
        ),
        Index("idx_raw_documents_published_at", "published_at"),
        Index("idx_raw_documents_status", "status"),
        Index("idx_raw_documents_source_id", "source_id"),
        Index("idx_raw_documents_organization_id", "organization_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    source_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False
    )

    organization_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True
    )

    url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)

    title: Mapped[str] = mapped_column(Text, nullable=False)

    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    published_at: Mapped[date | None] = mapped_column(Date, nullable=True)

    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    text: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(
        String(16), server_default="RAW", nullable=False
    )
