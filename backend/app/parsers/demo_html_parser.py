"""прогон HTMLParser по сайтам, вывод полных записей."""

from pprint import pprint

from .html_parser import HTMLParser

SITES = [
    ("https://www.micran.ru/about/news/", "АО НПФ «Микран»"),
    ("https://www.tomsk.ru/", "TOMSK.RU"),
]

MAX_RECORDS_PER_SITE = 3

for url, org in SITES:
    print("=" * 80)
    print("URL:", url)
    print("org:", org)
    try:
        with HTMLParser(url, org) as p:
            p.run()
            records = p.extract_records()

        print("records:", len(records))
        for i, rec in enumerate(records[:MAX_RECORDS_PER_SITE], 1):
            print("-" * 40)
            print(f"#{i}")
            pprint(rec, width=100, sort_dicts=False)
    except Exception as exc:
        print(f"ОШИБКА: {type(exc).__name__}: {exc}")
    print()
