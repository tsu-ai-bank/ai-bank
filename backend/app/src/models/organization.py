from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base

if TYPE_CHECKING:
    from src.models.raw_document import RawDocument

class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    inn: Mapped[str | None] = mapped_column(String(12), unique=True, nullable=True)

    raw_documents: Mapped[list[RawDocument]] = relationship(
                                                                back_populates="organization",
                                                                passive_deletes="all",
                                                                lazy="raise",
                                                            )
