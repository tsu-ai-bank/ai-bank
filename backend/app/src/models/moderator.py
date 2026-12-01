from datetime import datetime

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
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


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

    password_hash: Mapped[str] = mapped_column(Text, nullable=False)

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
