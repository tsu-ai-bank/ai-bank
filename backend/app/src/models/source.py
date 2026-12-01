from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base

if TYPE_CHECKING:
    from src.models.raw_document import RawDocument


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    domain: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)

    name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    raw_documents: Mapped[list[RawDocument]] = relationship(
                                                                back_populates="source",
                                                                passive_deletes="all",
                                                                lazy="raise",
                                                            )
