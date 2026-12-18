## Как добавить новый сайт
Парсер HTMLParser работает по конфигам: для каждого домена в SITE_CONFIGS (файл site_configs.py) задаётся, где на странице интересующие нас карточки с новостями и как из них извлекать поля. Новый сайт - новая запись в SITE_CONFIGS. Код парсера менять не нужно

## Структура конфига
SITE_CONFIGS - словарь конфигов для просматриваемых сайтов. Ключ словаря — домен. Значения — список SiteConfig (у одного домена может быть несколько конфигов для разных разделов)

SITE_CONFIGS: dict[str, list[SiteConfig]] = {
    "www.example.ru": [
        SiteConfig(
            path_prefix="/news/",
            item="div.news-card",
            fields={
                "title": FieldSpec("h2.news-card__title"),
                "url":   FieldSpec("a.news-card__link", attr="href"), #переход 
                                                на страницу новости из карточки
                "date":  FieldSpec("time.news-card__date", attr="datetime"),
            },
        ),
        SiteConfig(
            path_prefix="/job/",
            item="div.news-card",
            fields={
                "title": FieldSpec("h2.news-card__title"),
                "url":   FieldSpec("a.news-card__link", attr="href"),
                "date":  FieldSpec("time.news-card__date", attr="datetime"),
            },
            text_selector="div.article-text",
            pagination=PaginationSpec(
                url_template="https://example.ru/news/?page={page}",
                max_pages=45,
                page_param="page",
                by_offset=False,
            ),
        ),
    ],
}
## SiteConfig
Описание одного раздела сайта: где искать карточки (item), какие поля из них брать (fields), где полный текст (text_selector), на каких путях применять (path_prefix), как листать (pagination)

 Поле | Обязательно | По умолчанию | Описание |
|---|---|---|---|
| `item` | да | — | CSS-селектор карточки |
| `fields` | да | `{}` | `dict[str, FieldSpec]` интересующие разделы (title, url, date, text, …) |
| `container` | нет | `None` | ограничить поиск карточек блоком |
| `text_selector` | нет | `None` | селектор полного текста на странице новости |
| `path_prefix` | нет | `None` | `"/"` — главная; `"/novosti/"` — раздел; `None` — везде |
| `pagination` | нет | `None` | `PaginationSpec` |

## FieldSpec
Одно поле внутри карточки: CSS-селектор (selector) и как его обработать — взять атрибут (attr), вытащить regex-группу (regex), удалить лишнее (exclude), взять соседний элемент (sibling), собрать список (many/join)

| Поле | Обязательно | По умолчанию | Описание |
|---|---|---|---|
| `selector` | да | — | CSS-селектор внутри карточки |
| `attr` | нет | `None` | атрибут (`"href"`, `"src"`) вместо текста |
| `many` | нет | `False` | все совпадения (список) |
| `join` | нет | `" "` | разделитель для `many=True` |
| `regex` | нет | `None` | извлечь группу 1 из текста |
| `sibling` | нет | `False` | следующий элемент после карточки |
| `exclude` | нет | `None` | селектор, удаляемый из узла |

## PaginationSpec
Листание страниц: шаблон URL следующей страницы (url_template с {page}), максимум страниц (max_pages), имя query-параметра пагинации (page_param), в чём измеряется {page} — номер страницы или число пропущенных карточек (by_offset). Опционален: без него парсер берёт только первую страницу

| Поле | Обязательно | По умолчанию | Описание |
|---|---|---|---|
| `url_template` | да | — | шаблон URL с `{page}` |
| `max_pages` | нет | `50` | предохранитель |
| `page_param` | нет | `"page"` | query-параметр пагинации |
| `by_offset` | нет | `False` | `False` — номер страницы; `True` — число пропущенных карточек |

## Как найти селекторы
1) Открыть страницу-список (новости/вакансии) в браузере
2) Правый клик на первой карточке → посмотреть код (DevTools → Elements)
3) Найти обёртку карточки — элемент, внутри которого заголовок, дата, ссылка ( div или article).
4) Проверить в Console (F12 → Console):
    document.querySelectorAll("div.news-card").length   // > 0
Это будущий item. Подбирать, пока не станет > 0.
5) Поля внутри карточки — правый клик на заголовке/дате/ссылке → посмотреть код → взять класс/тег
    document.querySelector("div.news-card h2").innerText   // title
    document.querySelector("div.news-card a").href          // url
    document.querySelector("div.news-card time").datetime   // date
6) Полный текст — открыть отдельную новость, найти потенциальный блок статьи:
    document.querySelector("div.article-text")   // не null → text_selector

Важно: item — селектор карточки (повторяющийся блок), FieldSpec.selector — селекторы внутри карточки, text_selector — текст на странице новости. Проверять каждый селектор в Console через 
    querySelectorAll(...).length > 0 / querySelector(...) !== null