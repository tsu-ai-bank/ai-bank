# test.py
"""Печатает результат по каждому сайту."""

from html_parser import HTMLParser


SITES = [
    ("https://www.micran.ru/career/job/",                  "АО НПФ «Микран»"),
    ("https://www.micran.ru/about/news/",                  "АО НПФ «Микран»")

]


for url, org in SITES:
    print("URL:", url)
    print("org:", org)
    try:
        with HTMLParser(url, org) as p:
            p.run()
            data = p.to_dict()
            print("domain       :", data["domain"])
            print("title        :", data["title"])
            print("description  :", data["description"])
            print("publication  :", data["publication_date"])
            print("text длина   :", len(data["text"]), "символов")
            print("-" * 80)
            print("text")
            print(data["text"])
    except Exception as exc:
        print(f"ОШИБКА: {type(exc).__name__}: {exc}")
    print()
