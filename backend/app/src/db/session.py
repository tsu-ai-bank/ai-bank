from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (AsyncSession,
                                    async_sessionmaker,
                                    create_async_engine)

from src.core.config import get_settings


database_url = get_settings().database_url

if not database_url:
    raise RuntimeError("DATABASE_URL is not configured")


engine = create_async_engine(database_url,
                             pool_pre_ping=True)


async_session_factory = async_sessionmaker(bind=engine, 
                                           class_=AsyncSession,
                                           expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session