from datetime import datetime
from urllib.parse import urlsplit

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.time import utc_now
from src.core.url import normalize_url
from src.models import Organization, RawDocument, Source
from src.schemas.raw_document import RawDocumentCreate


async def get_or_create_source(
    session: AsyncSession,
    domain: str,
) -> int:
    domain = domain.strip().lower()

    statement = (
        insert(Source)
        .values(domain=domain)
        .on_conflict_do_nothing(index_elements=[Source.domain])
        .returning(Source.id)
    )

    result = await session.execute(statement)
    source_id = result.scalar_one_or_none()

    if source_id is not None:
        return source_id

    statement = select(Source.id).where(Source.domain == domain)
    result = await session.execute(statement)

    return result.scalar_one()


async def get_or_create_organization(
    session: AsyncSession,
    name: str | None,
) -> int | None:

    if name is None:
        return None

    name = name.strip()

    if not name:
        return None

    statement = (
        select(Organization.id)
        .where(func.lower(Organization.name) == func.lower(name))
        .order_by(Organization.id)
        .limit(1)
    )

    result = await session.execute(statement)
    organization_id = result.scalar_one_or_none()

    if organization_id is not None:
        return organization_id

    organization = Organization(name=name)
    session.add(organization)

    await session.flush()

    return organization.id


async def save_raw_documents(documents: list[dict]) -> dict[str, int]:
    from src.db.session import async_session_factory

    validated_documents = [
        RawDocumentCreate.model_validate(document) for document in documents
    ]

    saved = 0
    skipped = 0

    async with async_session_factory.begin() as session:
        await session.execute(select(func.pg_advisory_xact_lock(14, 1)))

        for document in validated_documents:
            url = normalize_url(document.url)
            domain = document.domain.lower()
            hostname = urlsplit(url).hostname

            if hostname != domain and not (
                hostname and hostname.endswith("." + domain)
            ):
                raise ValueError("Domain does not match URL")

            statement = select(RawDocument.id).where(RawDocument.url == url)

            result = await session.execute(statement)

            if result.scalar_one_or_none() is not None:
                skipped += 1
                continue

            source_id = await get_or_create_source(session, domain)

            organization_id = await get_or_create_organization(
                session, document.organization
            )

            published_at = document.publication_date

            if isinstance(published_at, datetime):
                published_at = published_at.date()

            statement = (
                insert(RawDocument)
                .values(
                    source_id=source_id,
                    organization_id=organization_id,
                    url=url,
                    title=document.title,
                    description=document.description,
                    published_at=published_at,
                    text=document.text,
                    status="RAW",
                    updated_at=utc_now(),
                )
                .on_conflict_do_nothing(index_elements=[RawDocument.url])
                .returning(RawDocument.id)
            )

            result = await session.execute(statement)

            if result.scalar_one_or_none() is None:
                skipped += 1
            else:
                saved += 1

    return {
        "saved": saved,
        "skipped": skipped,
    }
