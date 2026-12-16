import json
from datetime import UTC, datetime

import pytest
from app.parsers.hh_parser import HHParser

# ---------- helpers ----------


def _json_default(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Not serializable: {type(obj)}")


# ---------- _build_record ----------


def test_build_record_fields(parser, vacancy_detail):
    rec = parser._build_record(vacancy_detail)

    assert rec["organization"] == "ООО Ромашка"
    assert rec["url"] == "https://hh.ru/vacancy/111"
    assert rec["domain"] == "hh.ru"
    assert rec["title"] == "Python-разработчик"
    assert "Python" in rec["description"]
    assert rec["text"] == rec["description"]
    assert "publication_date" in rec


def test_build_record_html_stripped(parser, vacancy_detail):
    rec = parser._build_record(vacancy_detail)
    assert "<b>" not in rec["description"]
    assert "<p>" not in rec["description"]


def test_build_record_url_fallback(parser):
    payload = {
        "id": "999",
        "name": "Test",
        "published_at": "2024-06-01T12:00:00+0300",
        "employer": {"name": "X"},
        "description": "",
    }
    rec = parser._build_record(payload)
    assert rec["url"] == "https://hh.ru/vacancy/999"


# ---------- extract_records ----------


def test_extract_records_uses_search(parser, mocker, search_page):
    mocker.patch.object(parser, "_get_search_page", return_value=search_page)

    records = parser.extract_records()

    assert len(records) == 2
    assert records[0]["title"] == "Python-разработчик"
    assert records[1]["title"] == "Backend Python"


def test_extract_records_caches(parser, mocker, search_page):
    spy = mocker.patch.object(parser, "_get_search_page", return_value=search_page)

    parser.extract_records()
    parser.extract_records()

    assert spy.call_count == 1


def test_extract_records_force_refetch(parser, mocker, search_page):
    spy = mocker.patch.object(parser, "_get_search_page", return_value=search_page)

    parser.extract_records()
    parser.extract_records(force=True)

    assert spy.call_count == 2


def test_extract_records_stops_on_empty(parser, mocker):
    mocker.patch.object(
        parser, "_get_search_page", return_value={"items": [], "pages": 0}
    )
    assert parser.extract_records() == []


def test_extract_records_skips_missing_id(parser, mocker):
    page = {
        "items": [
            {"name": "No id", "employer": {"name": "X"}},
            {
                "id": "1",
                "name": "OK",
                "employer": {"name": "Y"},
                "published_at": "2024-06-01T12:00:00+0300",
            },
        ],
        "pages": 1,
    }
    mocker.patch.object(parser, "_get_search_page", return_value=page)

    records = parser.extract_records()
    assert len(records) == 1
    assert records[0]["title"] == "OK"


def test_extract_records_only_recent(parser, mocker):
    parser.only_recent = True
    old = "2000-01-01T00:00:00+00:00"
    fresh = datetime.now(UTC).isoformat()

    page = {
        "items": [
            {"id": "1", "name": "Old", "employer": {"name": "X"}, "published_at": old},
            {
                "id": "2",
                "name": "Fresh",
                "employer": {"name": "Y"},
                "published_at": fresh,
            },
        ],
        "pages": 1,
    }
    mocker.patch.object(parser, "_get_search_page", return_value=page)

    records = parser.extract_records()
    assert [r["title"] for r in records] == ["Fresh"]


# ---------- fetch_details ----------


def test_extract_records_fetch_details(parser, mocker, search_page, vacancy_detail):
    parser.fetch_details = True
    mocker.patch.object(parser, "_get_search_page", return_value=search_page)
    details = mocker.patch.object(
        parser, "_get_vacancy_details", return_value=vacancy_detail
    )

    records = parser.extract_records()

    assert details.call_count == 2
    assert all(r["title"] == "Python-разработчик" for r in records)


# ---------- JSON serialization ----------


def test_records_serialize_to_json(parser, mocker, search_page, tmp_path):
    mocker.patch.object(parser, "_get_search_page", return_value=search_page)
    records = parser.extract_records()

    out = tmp_path / "vacancies.json"
    with out.open("w", encoding="utf-8") as f:
        json.dump(records[:10], f, ensure_ascii=False, indent=2, default=_json_default)

    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert len(loaded) == 2
    assert isinstance(loaded[0]["publication_date"], str)


# ---------- валидация аргументов ----------


def test_empty_user_agent_raises():
    with pytest.raises(ValueError):
        HHParser(user_agent="", access_token="t", search_text="x")  # ← токен


def test_whitespace_user_agent_raises():
    with pytest.raises(ValueError):
        HHParser(user_agent="   ", access_token="t", search_text="x")  # ← токен


def test_empty_access_token_raises():
    with pytest.raises(ValueError):
        HHParser(user_agent="A/1.0 (a@b.com)", access_token="", search_text="x")


def test_whitespace_access_token_raises():
    with pytest.raises(ValueError):
        HHParser(user_agent="A/1.0 (a@b.com)", access_token="   ", search_text="x")


def test_per_page_clamped():
    p = HHParser(
        user_agent="A/1.0 (a@b.com)", access_token="t", search_text="x", per_page=500
    )
    assert p.per_page == 100
    p2 = HHParser(
        user_agent="A/1.0 (a@b.com)", access_token="t", search_text="x", per_page=0
    )
    assert p2.per_page == 1
