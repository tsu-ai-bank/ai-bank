"""Селекторы сайтов. Один домен может иметь несколько конфигов,
если это разные вкладки."""

from dataclasses import dataclass, field


@dataclass
class FieldSpec:
    """Селектор + необязательная обработка значения."""

    selector: str
    attr: str | None = None
    many: bool = False
    join: str = " "
    regex: str | None = None
    sibling: bool = False
    exclude: str | None = None


@dataclass
class PaginationSpec:
    """Как строить URL следующей страницы и когда останавливаться."""

    url_template: str  # шаблон с {page}
    max_pages: int = 50  # предохранитель
    page_param: str = (
        "page"  # имя query-параметра, по которому узнаём дочернюю страницу
    )
    by_offset: bool = False  # в {page} идёт число пропускаемых карточек


@dataclass
class SiteConfig:
    item: str
    fields: dict[str, FieldSpec] = field(default_factory=dict)
    container: str | None = None
    text_selector: str | None = None
    path_prefix: str | None = None
    pagination: PaginationSpec | None = None


SITE_CONFIGS: dict[str, list[SiteConfig]] = {
    "www.micran.ru": [
        SiteConfig(
            path_prefix="/about/news/",
            item="div.news__all > div.col-md-4",
            fields={
                "title": FieldSpec("p.post-title"),
                "date": FieldSpec("p.post-date"),
                "url": FieldSpec("a", attr="href"),
                "image": FieldSpec("div.card-info__image img", attr="src"),
            },
            text_selector="div.news-detail__text",
            pagination=PaginationSpec(
                url_template="https://www.micran.ru/about/news/?PAGEN_1={page}",
                max_pages=45,
                page_param="PAGEN_1",
            ),
        ),
    ],
    "tomsk.mk.ru": [
        SiteConfig(
            path_prefix="/",
            item="li.news-listing__item",
            fields={
                "title": FieldSpec("h3.news-listing__item-title"),
                "url": FieldSpec("a.news-listing__item-link", attr="href"),
                "time": FieldSpec("span.news-listing__item-time"),
            },
            text_selector="article.article__body",
        ),
    ],
    "www.tvtomsk.ru": [
        SiteConfig(
            path_prefix="/",
            item="article.box.story.shortstory",
            fields={
                "title": FieldSpec("div.box_in-title"),
                "url": FieldSpec("a.box_in", attr="href"),
                "date": FieldSpec("div.box_in-date"),
                "category": FieldSpec("div.badge-category"),
            },
            text_selector="div.article__content",
        ),
    ],
    "www.tomsk.ru": [
        SiteConfig(
            path_prefix="/",
            item="div.post-item, div.post-large",
            fields={
                "title": FieldSpec(".post-item__title"),
                "url": FieldSpec(".post-item__title a", attr="href"),
                "date": FieldSpec(".post-item__time"),
                "category": FieldSpec(".post-item__categories a"),
            },
            text_selector="div.article__content",
        ),
    ],
    "www.gorsetitomsk.ru": [
        SiteConfig(
            path_prefix="/",
            item="h2.newsflash-title_last_news",
            fields={
                "title": FieldSpec("a", regex=r"\d{2}\.\d{2}\.\d{4}\s+(.+)"),
                "date": FieldSpec("a", regex=r"(\d{2}\.\d{2}\.\d{4})"),
                "url": FieldSpec("a", attr="href"),
                "text": FieldSpec(
                    "div.introtext_last_news", sibling=True, exclude="a.readmore"
                ),
            },
            text_selector="div.item-page__text",
        ),
        SiteConfig(
            path_prefix="/novosti/",
            item='div[itemprop="blogPost"]',
            fields={
                "title": FieldSpec(
                    'h2[itemprop="name"] a', regex=r"\d{2}\.\d{2}\.\d{4}\s+(.+)"
                ),
                "date": FieldSpec(
                    'h2[itemprop="name"] a', regex=r"(\d{2}\.\d{2}\.\d{4})"
                ),
                "url": FieldSpec('h2[itemprop="name"] a', attr="href"),
                "text": FieldSpec("div.introtext", exclude="p.readmore"),
            },
            text_selector="div.item-page__text",
            pagination=PaginationSpec(
                url_template="https://www.gorsetitomsk.ru/novosti/?start={page}",
                max_pages=35,
                page_param="start",
                by_offset=True,
            ),
        ),
    ],
}
