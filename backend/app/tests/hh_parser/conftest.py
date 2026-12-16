import json
from pathlib import Path

import pytest

from app.parsers.hh_parser import HHParser


@pytest.fixture
def parser():
    """HHParser с фиктивным user_agent и токеном, без сети (fetch_details=False)."""
    p = HHParser(
        user_agent="TestParser/1.0 (test@example.com)",
        access_token="test-token",          # ← добавили
        search_text="Python",
        area=1,
        per_page=2,
        max_pages=1,
        fetch_details=False,
        delay=0.0,
        only_recent=False,
    )
    yield p
    close = getattr(p, "close", None)
    if callable(close):
        close()


@pytest.fixture
def search_page():
    """Пример ответа /vacancies (search)."""
    return {
        "items": [
            {
                "id": "111",
                "name": "Python-разработчик",
                "alternate_url": "https://hh.ru/vacancy/111",
                "published_at": "2024-06-01T12:00:00+0300",
                "employer": {"name": "ООО Ромашка"},
                "description": "<p>Требуется <b>Python</b></p>",
            },
            {
                "id": "222",
                "name": "Backend Python",
                "alternate_url": "https://hh.ru/vacancy/222",
                "published_at": "2024-05-01T10:00:00+0300",
                "employer": {"name": "ИП Иванов"},
                "description": "<p>Django, FastAPI</p>",
            },
        ],
        "pages": 1,
    }


@pytest.fixture
def vacancy_detail():
    """Пример ответа /vacancies/{id}."""
    return {
        "id": "111",
        "name": "Python-разработчик",
        "alternate_url": "https://hh.ru/vacancy/111",
        "published_at": "2024-06-01T12:00:00+0300",
        "employer": {"name": "ООО Ромашка"},
        "description": "<p>Требуется <b>Python</b> разработчик</p>",
    }