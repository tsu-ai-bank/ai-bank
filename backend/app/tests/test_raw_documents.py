import asyncio
import os
from uuid import uuid4

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)

from src.models import Organization, RawDocument, Source
from src.services.raw_documents import save_raw_documents

pytestmark = pytest.mark.anyio


@pytest.fixture
async def storage_test():
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    engine = create_async_engine(database_url)

    factory = async_sessionmaker(engine, expire_on_commit=False)

    test_id = uuid4().hex
    domain = f"{test_id}.example.org"
    organization = f"Тестовая организация {test_id}"

    documents = [
        {
            "organization": organization,
            "url": f"https://{domain}/vacancy/1",
            "domain": domain,
            "title": "Python-разработчик",
            "description": None,
            "publication_date": None,
            "text": "Требуется разработчик Python",
        },
        {
            "organization": organization,
            "url": f"https://{domain}/vacancy/2",
            "domain": domain,
            "title": "Backend-разработчик",
            "description": None,
            "publication_date": None,
            "text": "Разработка REST API",
        },
    ]

    try:
        yield factory, documents
    finally:
        try:
            async with factory.begin() as session:
                await session.execute(
                    delete(RawDocument).where(
                        RawDocument.url.in_([document["url"] for document in documents])
                    )
                )

                await session.execute(delete(Source).where(Source.domain == domain))
                await session.execute(
                    delete(Organization).where(Organization.name == organization)
                )
        finally:
            await engine.dispose()


async def test_save_raw_documents_twice(storage_test):
    factory, documents = storage_test

    first_result = await save_raw_documents(documents, session_factory=factory)

    second_result = await save_raw_documents(documents, session_factory=factory)

    assert first_result == {"saved": 2, "skipped": 0}
    assert second_result == {"saved": 0, "skipped": 2}

    async with factory() as session:
        result = await session.scalars(
            select(RawDocument).where(
                RawDocument.url.in_([document["url"] for document in documents])
            )
        )

        rows = result.all()

        assert len(rows) == 2
        assert all(row.status == "RAW" for row in rows)
        assert len({row.source_id for row in rows}) == 1
        assert len({row.organization_id for row in rows}) == 1
        assert rows[0].organization_id is not None


async def test_normalized_url_duplicate(storage_test):
    factory, documents = storage_test
    document = documents[0]

    duplicate = {**document, "url": document["url"] + "/?utm_source=test#description"}

    result = await save_raw_documents([document, duplicate], session_factory=factory)

    assert result == {"saved": 1, "skipped": 1}


async def test_parallel_save(storage_test):
    factory, documents = storage_test

    results = await asyncio.gather(
        save_raw_documents(
            documents,
            session_factory=factory,
        ),
        save_raw_documents(documents, session_factory=factory),
    )

    assert sum(result["saved"] for result in results) == 2
    assert sum(result["skipped"] for result in results) == 2

    async with factory() as session:
        result = await session.scalars(
            select(Organization).where(
                Organization.name == documents[0]["organization"]
            )
        )

        assert len(result.all()) == 1


async def test_missing_organization(storage_test):
    factory, documents = storage_test

    document = {**documents[0], "organization": None}

    result = await save_raw_documents([document], session_factory=factory)
    assert result == {"saved": 1, "skipped": 0}

    async with factory() as session:
        row = await session.scalar(
            select(RawDocument).where(RawDocument.url == document["url"])
        )

        assert row is not None
        assert row.organization_id is None
        assert row.status == "RAW"


async def test_duplicate_preserves_status(storage_test):
    factory, documents = storage_test

    await save_raw_documents(documents, session_factory=factory)

    async with factory.begin() as session:
        await session.execute(
            update(RawDocument)
            .where(RawDocument.url == documents[0]["url"])
            .values(status="APPROVED")
        )

    result = await save_raw_documents(documents, session_factory=factory)

    assert result == {"saved": 0, "skipped": 2}

    async with factory() as session:
        status = await session.scalar(
            select(RawDocument.status).where(RawDocument.url == documents[0]["url"])
        )

        assert status == "APPROVED"


async def test_save_rollback(storage_test):
    factory, documents = storage_test
    invalid_document = {**documents[1], "domain": "wrong.example.org"}

    with pytest.raises(ValueError):
        await save_raw_documents(
            [documents[0], invalid_document], session_factory=factory
        )

    async with factory() as session:
        result = await session.scalar(
            select(RawDocument.id).where(RawDocument.url == documents[0]["url"])
        )

        assert result is None

        source = await session.scalar(
            select(Source.id).where(Source.domain == documents[0]["domain"])
        )

        assert source is None

        organization = await session.scalar(
            select(Organization.id).where(
                Organization.name == documents[0]["organization"]
            )
        )

        assert organization is None
