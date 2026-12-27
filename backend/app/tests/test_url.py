import pytest

from src.core.url import normalize_url


@pytest.mark.parametrize(
    "url",
    [
        "https://HH.RU/vacancy/111",
        "https://hh.ru/vacancy/111/",
        "https://hh.ru/vacancy/111#description",
        "https://hh.ru/vacancy/111?utm_source=search",
        "  https://hh.ru/vacancy/111  ",
    ],
)
def test_normalize_duplicate_urls(url):
    assert normalize_url(url) == "https://hh.ru/vacancy/111"


def test_preserve_query_params():
    url = "https://example.ru/news?id=15&category=2&utm_source=test"

    assert normalize_url(url) == ("https://example.ru/news?category=2&id=15")


def test_preserve_path_case():
    url = "https://EXAMPLE.RU/News/Article"

    assert normalize_url(url) == "https://example.ru/News/Article"


def test_root_url():
    assert normalize_url("https://example.ru") == "https://example.ru/"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "invalid-url",
        "ftp://example.ru",
        "https://",
    ],
)
def test_invalid_url(url):
    with pytest.raises(ValueError):
        normalize_url(url)
