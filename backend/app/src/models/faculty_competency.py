from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base

if TYPE_CHECKING:
    from src.models.faculty import Faculty


class FacultyCompetency(Base):
    __tablename__ = "faculty_competencies"

    __table_args__ = (
        UniqueConstraint(
            "faculty_id",
            "code",
            name="uq_faculty_competencies_faculty_id_code",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    faculty_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("faculties.id", ondelete="RESTRICT"),
        nullable=False,
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    faculty: Mapped[Faculty] = relationship(
        back_populates="competencies",
        lazy="raise",
    )
