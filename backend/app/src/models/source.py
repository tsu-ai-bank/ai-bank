from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(BigInteger,
                                     primary_key=True
                                    )

    domain: Mapped[str] = mapped_column(String(255), 
                                        unique=True, 
                                        nullable=False
                                        )

    name: Mapped[str | None] = mapped_column(String(255), 
                                             nullable=True
                                            )