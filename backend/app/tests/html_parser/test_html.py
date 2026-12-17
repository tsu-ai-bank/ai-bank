"""Простой pytest-тест HTMLParser на сохранённом HTML (без сети)."""

import logging

import pytest

from parsers.html_parser import HTMLParser
from parsers.site_configs import SITE_CONFIGS, FieldSpec, SiteConfig

LIST_HTML = """<html><body>
  <div class="card">
    <h3>Первая новость</h3>
    <a href="/v/1">link</a>
    <time datetime="2026-12-01">1 дек</time>
    <div class="announce">Анонс первой новости</div>
  </div>
  <div class="card">
    <h3>Вторая новость</h3>
    <a href="/v/2">link</a>
    <time datetime="2026-12-02">2 дек</time>
    <div class="announce">Анонс второй новости</div>
  </div>
</body></html>"""

DETAIL_HTML = """<html><body>
  <header>Меню сайта</header>
  <div class="article">Полный текст новости {id}</div>
  <footer>Подвал сайта</footer>
</body></html>"""

EMPTY_HTML = "<html><body>пусто</body></html>"


class FakeResponse:
    """Заглушка requests.Response: только .text и .url."""

    def __init__(self, text: str, url: str):
        self.text = text
        self.url = url


@pytest.fixture
def example_config(monkeypatch):
    """Конфиг для example.ru: карточка div.card, текст статьи — div.article."""
    cfg = SiteConfig(
        path_prefix="/",
        item="div.card",
        fields={
            "title": FieldSpec("h3"),
            "url": FieldSpec("a", attr="href"),
            "date": FieldSpec("time", attr="datetime"),
        },
        text_selector="div.article",
    )
    monkeypatch.setitem(SITE_CONFIGS, "example.ru", [cfg])
    return cfg


def make_parser(monkeypatch, list_html, detail_html=None, url="https://example.ru/"):
    """HTMLParser с подменённым fetch(): список и деталь — из строк."""
    parser = HTMLParser(url, "Тест")
    def fake_fetch(u=None, **_kwargs):
        u = u or url
        if u.endswith("/v/1"):
            return FakeResponse(detail_html.format(id=1) if detail_html else "", u)
        if u.endswith("/v/2"):
            return FakeResponse(detail_html.format(id=2) if detail_html else "", u)
        return FakeResponse(list_html, u)

    monkeypatch.setattr(parser, "fetch", fake_fetch)
    return parser


def test_collect_parses_cards(monkeypatch, example_config):
    parser = make_parser(monkeypatch, LIST_HTML, DETAIL_HTML)
    text = parser.collect()

    assert len(parser.items) == 2
    assert parser.items[0]["title"] == "Первая новость"
    assert parser.items[0]["url"] == "https://example.ru/v/1"
    assert parser.items[0]["date"] == "2026-12-01"
    assert "Первая новость" in text


def test_extract_records_one_doc_per_card(monkeypatch, example_config):
    parser = make_parser(monkeypatch, LIST_HTML, DETAIL_HTML)
    parser.collect()
    records = parser.extract_records()

    assert len(records) == 2
    assert records[0]["url"] == "https://example.ru/v/1"
    assert records[0]["title"] == "Первая новость"
    assert records[0]["domain"] == "example.ru"
    assert "Полный текст новости 1" in records[0]["text"]
    assert records[1]["url"] == "https://example.ru/v/2"


def test_no_cards_logs_warning_and_returns_empty(monkeypatch, example_config, caplog):
    parser = make_parser(monkeypatch, EMPTY_HTML)

    with caplog.at_level(logging.WARNING):
        text = parser.collect()

    assert parser.items == []
    assert text == ""
    assert any(
        "no matching SiteConfig or cards" in r.message for r in caplog.records
    )


def test_no_config_logs_warning_and_returns_empty(monkeypatch, caplog):
    parser = HTMLParser("https://no-config.ru/", "Тест")
    html = "<html><body><h1>Привет</h1><script>x=1</script><p>Мир</p></body></html>"
    monkeypatch.setattr(
        parser,
        "fetch",
        lambda u=None, **_kw: FakeResponse(html, "https://no-config.ru/"),
    )

    with caplog.at_level(logging.WARNING):
        text = parser.collect()

    assert parser.items == []
    assert text == ""
    assert any(
        "no matching SiteConfig or cards" in r.message for r in caplog.records
    )