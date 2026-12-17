"""HTML-парсер: карточки по конфигу, полный текст — по ссылкам. Пагинация — в collect()"""

import copy
import html as _html
import logging
import re
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import requests
import soupsieve
from bs4 import BeautifulSoup

from base_parser import BaseParser, RobotsDisallowedError
from site_configs import FieldSpec, SiteConfig, SITE_CONFIGS

logger = logging.getLogger(__name__)

class HTMLParser(BaseParser):
    """HTML-парсер. Конфиги берутся из site_configs.SITE_CONFIGS по self.domain."""

    _BOILERPLATE_RE = re.compile(
        r"<(nav|header|footer|aside)\b[^>]*>.*?</\1>"
        r"|<div\b[^>]*\b(?:id|class)=[\"'][^\"']*"
        r"(?:footer|foot|bottom|bottombar|copyright)[^\"']*[\"'][^>]*>.*?</div>",
        re.I | re.S,
    )
    _FORM_RE = re.compile(r"<form\b[^>]*>.*?</form>", re.I | re.S)
    _COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
    _SCRIPT_RE = re.compile(r"<(script|style|noscript)\b[^>]*>.*?</\1>", re.I | re.S)
    _TAG_RE = re.compile(r"<[^>]+>")
    _TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.I | re.S)
    _DESC_RE = re.compile(
        r'<meta\s+[^>]*name=["\']description["\'][^>]*content=["\']([^"\']*)["\']',
        re.I,
    )
    _META_DATE_RE = re.compile(
        r'<meta\s+[^>]*(?:property|name)=["\']'
        r'(?:article:published_time|datePublished)["\'][^>]*content=["\']([^"\']*)["\']',
        re.I,
    )

    _TEXT_SKIP_FIELDS = frozenset({"url", "image"})

    items: list[dict[str, Any]]

    def __init__(self, url: str, organization: str, **kwargs):
        super().__init__(url, organization, **kwargs)
        self.items = []
        self.title = None
        self.description = None
        self.publication_date = None
        self.final_url = url
        self.card_count = 0  # карточек на странице до фильтра по дате
        self.pagination_error = None
        self._cfg: SiteConfig | None = None
        self._records_cache: list[dict] | None = None

    def collect(self) -> str:
        """Собрать карточки со страницы списка (и пагинации). Полный текст — в extract_records."""
        resp = self.fetch()
        html = resp.text
        self.final_url = resp.url or self.url
        self.items = []
        self.card_count = 0
        self.pagination_error = None
        self._cfg = None

        self.extract_metadata(html)

        for cfg in self._configs_for_path():
            structured = self._parse_structured(html, cfg)
            if structured is None:
                continue

            self._cfg = cfg
            self.card_count = len(structured)
            self.items = self._fresh_items(structured)

            if (
                self.items
                and cfg.pagination is not None
                and self._should_paginate(cfg)
            ):
                extra = self._crawl_pages(cfg)
                self.items.extend(extra)

            latest = self._latest_date(self.items)
            if latest is not None:
                self.publication_date = latest

            return self._items_to_text(self.items)

        logger.warning(
            "no matching SiteConfig or cards for %s; skip save",
            self._safe_url(self.url),
        )
        self.items = []
        return ""

    def extract_metadata(self, payload: str) -> None:
        """title, description, publication_date из <meta> (без BeautifulSoup)."""
        m = self._TITLE_RE.search(payload)
        self.title = _html.unescape(m.group(1)) if m else None

        m = self._DESC_RE.search(payload)
        self.description = _html.unescape(m.group(1)) if m else None

        m = self._META_DATE_RE.search(payload)
        self.publication_date = self.parse_date(m.group(1)) if m else None

    def extract_records(self, *, force: bool = False) -> list[dict]:
        """
        Список документов: каждая карточка — отдельная запись.

        Логика:
        - если в карточке есть url → переход им и берём полный текст;
        - если url нет (или деталь не удалось получить) → используем данные с карточки.
        """
        if self._records_cache is not None and not force:
            return self._records_cache

        if not self.items:
            self.collect()

        cfg = self._cfg
        records: list[dict] = []

        for row in self.items:
            detail_url = row.get("url")
            card_text = row.get("text")

            if detail_url and cfg is not None:
                full_text = self._get_detail_text(detail_url, cfg)
                if full_text:
                    row["text"] = full_text

            title = self.clean_field(row.get("title"))
            text = self.clean_text(row.get("text") or card_text or "")
            pub = row.get("date")
            if pub is not None and not isinstance(pub, datetime):
                pub = self.parse_date(pub)
            item_url = detail_url or self.url
            domain = (urlparse(item_url).hostname or "").lower() or self.domain

            records.append(
                {
                    "organization": self.organization,
                    "url": item_url,
                    "domain": domain,
                    "title": title,
                    "description": self.clean_field(row.get("description")),
                    "publication_date": pub,
                    "text": text,
                }
            )

        self._records_cache = records
        return records

    def _configs_for_path(self) -> list[SiteConfig]:
        configs = SITE_CONFIGS.get(self.domain, [])
        if isinstance(configs, SiteConfig):
            configs = [configs]
        path = urlparse(self.url).path or "/"
        matching = [
            cfg
            for cfg in configs
            if not cfg.path_prefix
            or (
                path == "/"
                if cfg.path_prefix == "/"
                else path.startswith(cfg.path_prefix)
            )
        ]
        return sorted(matching, key=lambda c: len(c.path_prefix or ""), reverse=True)

    def _parse_structured(self, html: str, cfg: SiteConfig):
        soup = BeautifulSoup(html, "html.parser")
        scope = soup.select_one(cfg.container) if cfg.container else soup
        if scope is None:
            return None
        cards = scope.select(cfg.item)
        if not cards:
            return None
        result = []
        for card in cards:
            row = {}
            for name, spec in cfg.fields.items():
                row[name] = self._extract(card, spec)
            result.append(row)
        return result

    def _extract(self, card, spec: FieldSpec):
        if spec.sibling:
            nodes = []
            for node in card.find_next_siblings():
                if soupsieve.match(spec.selector, node):
                    nodes = [node]
                    break
                if node.name == card.name and node.get("class") == card.get("class"):
                    break
        elif spec.many:
            nodes = card.select(spec.selector)
        else:
            node = card.select_one(spec.selector)
            nodes = [node] if node else []
        values = []
        for node in nodes:
            if spec.exclude:
                node = copy.copy(node)
                for bad in node.select(spec.exclude):
                    bad.decompose()
            value = node.get(spec.attr) if spec.attr else node.get_text(" ", strip=True)
            if value:
                value = _html.unescape(value)
            if value and spec.regex:
                m = re.search(spec.regex, value)
                value = m.group(1) if m else None
            if value and spec.attr in ("href", "src"):
                value = urljoin(self.final_url, value)
            if value:
                values.append(value)
        if spec.many:
            return spec.join.join(values) if values else None
        return values[0] if values else None

    def _latest_date(self, items: list[dict]) -> datetime | None:
        dates = []
        for row in items:
            value = row.get("date")
            if not value:
                continue
            dt = value if isinstance(value, datetime) else self.parse_date(value)
            if dt is not None:
                dates.append(dt)
        return max(dates) if dates else None

    def _fresh_items(self, items: list[dict]) -> list[dict]:
        """Только свежие карточки. Нет даты — считается свежей, как в базе."""
        return [
            row
            for row in items
            if self.is_recent(self.parse_date(row.get("date")), self.MAX_AGE_DAYS)
        ]

    @classmethod
    def _items_to_text(cls, items: list[dict]) -> str:
        parts = []
        for row in items:
            for key, value in row.items():
                if key in cls._TEXT_SKIP_FIELDS:
                    continue
                if value:
                    parts.append(str(value))
        return "\n".join(parts)

    def _should_paginate(self, cfg: SiteConfig) -> bool:
        qs = parse_qs(urlparse(self.url).query)
        return cfg.pagination.page_param not in qs

    def _crawl_pages(self, cfg: SiteConfig) -> list[dict]:
        def key(row):
            return row.get("url") or (row.get("title"), row.get("date"))

        collected: list[dict] = []
        seen = {key(row) for row in self.items}
        offset = self.card_count
        for page in range(2, cfg.pagination.max_pages + 1):
            value = offset if cfg.pagination.by_offset else page
            url = cfg.pagination.url_template.format(page=value)
            try:
                with type(self)(
                    url,
                    self.organization,
                    user_agent=self.user_agent,
                    timeout=self.timeout,
                    delay=self.delay,
                    respect_robots=self.respect_robots,
                    session=self._session,
                ) as p:
                    p.MAX_AGE_DAYS = self.MAX_AGE_DAYS
                    p.collect()
            except (requests.RequestException, RobotsDisallowedError, ValueError) as exc:
                self.pagination_error = exc
                logger.warning(
                    "pagination stopped at page %d of %s: %s: %s",
                    page,
                    self._safe_url(url),
                    type(exc).__name__,
                    exc,
                )
                break
            new = [row for row in p.items if key(row) not in seen]
            if not new:
                break
            seen.update(key(row) for row in new)
            collected.extend(new)
            offset += p.card_count
        return collected

    def _get_detail_text(self, url: str, cfg: SiteConfig) -> str:
        """Полный текст: по text_selector из конфига или _plain_text страницы."""
        try:
            resp = self.fetch(url)
            html = resp.text
            if cfg.text_selector:
                soup = BeautifulSoup(html, "html.parser")
                node = soup.select_one(cfg.text_selector)
                if node:
                    return node.get_text(" ", strip=True)
            return self._plain_text(html)
        except (requests.RequestException, RobotsDisallowedError, ValueError) as exc:
            logger.warning(
                "detail fetch failed for %s: %s: %s",
                self._safe_url(url),
                type(exc).__name__,
                exc,
            )
            return ""

    def _plain_text(self, html: str) -> str:
        text = self._SCRIPT_RE.sub(" ", html)
        text = self._COMMENT_RE.sub(" ", text)
        text = self._BOILERPLATE_RE.sub(" ", text)
        text = self._FORM_RE.sub(" ", text)
        text = self._TAG_RE.sub(" ", text)
        return _html.unescape(text)

def run_html_parser(url: str, organization: str) -> list[dict]:
    """Точка входа: собрать карточки по URL, сохранить, вернуть список документов."""
    with HTMLParser(url, organization) as p:
        records = p.extract_records()
        try:
            p.save(records)
        except ImportError as exc:
            logger.warning("save skipped: %s", exc)
        return records