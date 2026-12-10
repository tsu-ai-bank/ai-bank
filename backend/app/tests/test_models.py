from sqlalchemy.orm import configure_mappers

import src.models  # noqa: F401
from src.db.base import Base


def test_database_tables():
    expected_tables = {
        "faculties",
        "sources",
        "organizations",
        "raw_documents",
        "faculty_competencies",
        "moderators",
        "project_passports",
        "passport_generations",
    }

    assert set(Base.metadata.tables) == expected_tables


def test_model_relationships():
    configure_mappers()


def test_database_foreign_keys():
    foreign_keys = sum(
        len(table.foreign_keys) for table in Base.metadata.tables.values()
    )

    assert foreign_keys == 9


def test_project_passport_columns():
    table = Base.metadata.tables["project_passports"]

    assert "recommended_course" not in table.columns
    assert "title" in table.columns
    assert "passport_data" in table.columns
    assert not table.columns.title.nullable
    assert not table.columns.passport_data.nullable


def test_moderator_authentication_fields():
    table = Base.metadata.tables["moderators"]

    assert table.columns.password_hash.nullable
    assert table.columns.tsu_user_id.nullable
    assert table.columns.tsu_user_id.unique


def test_passport_generation_error():
    table = Base.metadata.tables["passport_generations"]

    assert table.columns.error.nullable
    assert table.columns.error.type.none_as_null
    assert not table.columns.status.nullable
    assert not table.columns.error.foreign_keys
