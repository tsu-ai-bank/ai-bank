from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base

if TYPE_CHECKING:
    from src.models.faculty_competency import FacultyCompetency
    from src.models.moderator import Moderator
    from src.models.passport_generation import PassportGeneration
    from src.models.project_passport import ProjectPassport


class Faculty(Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    competencies: Mapped[list[FacultyCompetency]] = relationship(
        back_populates="faculty",
        passive_deletes="all",
        lazy="raise",
    )

    moderators: Mapped[list[Moderator]] = relationship(
        back_populates="faculty",
        passive_deletes="all",
        lazy="raise",
    )

    project_passports: Mapped[list[ProjectPassport]] = relationship(
        back_populates="faculty",
        passive_deletes="all",
        lazy="raise",
    )

    passport_generations: Mapped[list[PassportGeneration]] = relationship(
        back_populates="faculty",
        passive_deletes="all",
        lazy="raise",
    )
