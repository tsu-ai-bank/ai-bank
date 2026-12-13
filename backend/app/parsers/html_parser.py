"""HTML-парсер: с конфигом — карточки, без — текст. Пагинация — в collect().
 
База (BaseParser): fetch, clean_text, clean_field, parse_date, is_fresh,
to_dict, save.
Наследник: collect (fetch + метаданные + конфиг/fallback + пагинация),
extract_metadata, _parse_structured, _extract, _latest_date,
_items_to_text, _plain_text, _crawl_pages, _should_paginate.
"""
 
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
    re.I | re.S,)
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
 
    def __init__(
        self, url: str, organization: str, *, use_configs: bool = True, **kwargs
    ):
        super().__init__(url, organization, **kwargs)
        self.use_configs = use_configs
        self.items = []
        self.title = None
        self.description = None
        self.publication_date = None
        self.html = ""
        self.final_url = url
        self.card_count = 0  # карточек на странице до фильтра по дате
        self.pagination_error = None  # почему листание прервалось
 
    def collect(self) -> str:
        resp = self.fetch()
        html = self.html = resp.text
        self.final_url = resp.url or self.url
        self.items = []
        self.card_count = 0
        self.pagination_error = None
 
        self.extract_metadata(html)
 
        if self.use_configs:
            for cfg in self._configs_for_path():
                structured = self._parse_structured(html, cfg)
                if structured is None:
                    continue
 
                self.card_count = len(structured)
                self.items = self._fresh_items(structured)
                latest = self._latest_date(structured)
                if latest is not None:
                    self.publication_date = latest
 
                # на странице нет свежих карточек - дальше только старее
                if self.items and cfg.pagination is not None and self._should_paginate(cfg):
                    extra = self._crawl_pages(cfg)
                    self.items.extend(extra)
                    latest = self._latest_date(self.items)
                    if latest is not None:
                        self.publication_date = latest
 
                return self._items_to_text(self.items)
 
        return self._plain_text(html)
 
    def extract_metadata(self, payload: str) -> None:
        """title, description, publication_date из <meta> (без BeautifulSoup)."""
        m = self._TITLE_RE.search(payload)
        self.title = _html.unescape(m.group(1)) if m else None
 
        m = self._DESC_RE.search(payload)
        self.description = _html.unescape(m.group(1)) if m else None
 
        m = self._META_DATE_RE.search(payload)
        self.publication_date = self.parse_date(m.group(1)) if m else None
 
    def _configs_for_path(self) ->list[SiteConfig]:
        configs = SITE_CONFIGS.get(self.domain, [])
        if isinstance(configs, SiteConfig):
            configs = [configs]
        path = urlparse(self.url).path or "/"
        matching = [
            cfg for cfg in configs
            if not cfg.path_prefix
            or (path == "/" if cfg.path_prefix == "/" else path.startswith(cfg.path_prefix))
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
            # find_next_sibling() понимает только имя тега, не CSS-селектор
            nodes = []
            for node in card.find_next_siblings():
                if soupsieve.match(spec.selector, node):
                    nodes = [node]
                    break
                if node.name == card.name and node.get("class") == card.get("class"):
                    break  # началась следующая карточка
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
        """Только свежие карточки. Нет даты - считается свежей, как в базе."""
        return [
            row for row in items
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
        """Листать только с «первой» страницы"""
        qs = parse_qs(urlparse(self.url).query)
        return cfg.pagination.page_param not in qs
 
    def _crawl_pages(self, cfg: SiteConfig) -> list[dict]:
        """Страницы 2..max_pages, пока на них есть новые свежие карточки."""
        def key(row):
            return row.get("url") or (row.get("title"), row.get("date"))
 
        collected: list[dict] = []
        seen = {key(row)for row in self.items}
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
                    p.run()
            except (requests.RequestException, RobotsDisallowedError, ValueError) as exc:
                self.pagination_error = exc
                logger.warning(
                    "pagination stopped at page %d of %s: %s: %s",
                    page, self._safe_url(url), type(exc).__name__, exc,
                )
                break
            new = [row for row in p.items if key(row) not in seen]
            if not new:
                break  # карточек нет, все старые или уже были
            seen.update(key(row) for row in new)
            collected.extend(new)
            offset += p.card_count
        return collected
 
    def _plain_text(self, html: str) -> str:
        text = self._SCRIPT_RE.sub(" ", html)
        text = self._COMMENT_RE.sub(" ", text)
        text = self._BOILERPLATE_RE.sub(" ", text)
        text = self._FORM_RE.sub(" ", text)
        text = self._TAG_RE.sub(" ", text)
        return _html.unescape(text)