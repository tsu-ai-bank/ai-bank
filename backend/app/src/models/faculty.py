from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Faculty(Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(BigInteger,
                                     primary_key=True
                                    )

    code: Mapped[str] = mapped_column(String(64),
                                        unique=True,
                                        nullable=False
                                    )

    name: Mapped[str] = mapped_column(String(255),
                                        nullable=False
                                    )