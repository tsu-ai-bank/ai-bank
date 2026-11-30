from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(BigInteger,
                                    primary_key=True
                                    )

    name: Mapped[str] = mapped_column(String(255),
                                      nullable=False
                                    )

    inn: Mapped[str | None] = mapped_column(String(12),
                                            unique=True,
                                            nullable=True
                                            )