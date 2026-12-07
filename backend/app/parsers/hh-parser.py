import html
import json
import re
from datetime import datetime
from typing import Optional
import requests
from bs4 import BeautifulSoup
from .base_parser import BaseParser


class HHParser(BaseParser):
    API_URL = "https://api.hh.ru/vacancies"
    ORGANIZATION = "HeadHunter"

    def __init__(
        self,
        *,
        access_token: Optional[str] = None,
        user_agent: str,
        search_text: str,
        area: int = 1,
        per_page: int = 20,
        max_pages: int = 2,
        fetch_details: bool = True,
        delay: float = 1.0,
        respect_robots: bool = True,
        only_recent: bool = False,
    ):
        super().__init__(
            url=self.API_URL,
            organization=self.ORGANIZATION,
            user_agent=user_agent,
            delay=delay,
            respect_robots=respect_robots,
        )

        self.search_text = search_text
        self.area = area
        self.per_page = min(max(per_page, 1), 100)
        self.max_pages = max(max_pages, 1)
        self.fetch_details = fetch_details
        self.only_recent = only_recent

        self.headers = {
            "HH-User-Agent": user_agent,
            "Accept": "application/json",
        }

        if access_token:
            self.headers["Authorization"] = f"Bearer {access_token}"

        self._records_cache = None

    def _get_json(self, url: str, params=None) -> dict:
        """Выполнить запрос к API и вернуть JSON."""
        response = self.fetch(
            url,
            params=params,
            headers=self.headers,
        )
        return response.json()

    def _get_search_page(self, page: int) -> dict:
        """Получить одну страницу результатов поиска."""
        params = {
            "text": self.search_text,
            "area": self.area,
            "per_page": self.per_page,
            "page": page,
        }

        return self._get_json(self.API_URL, params=params)

    def _get_vacancy_details(self, vacancy_id: str) -> dict:
        """Получить полную информацию о вакансии."""
        url = f"{self.API_URL}/{vacancy_id}"
        return self._get_json(url)

    def extract_metadata(self, payload: dict) -> None:
        """
        Извлечь стандартные метаданные BaseParser
        из JSON-объекта вакансии.
        """
        self.title = payload.get("name")

        description_html = (
            payload.get("description")
            or ""
        )

        soup = BeautifulSoup(description_html, "html.parser")
        self.description = soup.get_text(" ", strip=True)

        published_at = payload.get("published_at")
        self.publication_date = self.parse_date(published_at)


    def _build_record(self, payload: dict) -> dict:
        """Преобразовать вакансию HH в документ для таблицы documents."""

        self.extract_metadata(payload)

        description = self.clean_text(self.description or "")

        title = self.clean_field(self.title)
        description = self.clean_field(description)

        vacancy_id = str(payload.get("id", ""))

        vacancy_url = (
            payload.get("alternate_url")
            or f"https://hh.ru/vacancy/{vacancy_id}"
        )

        published = self.parse_date(payload.get("published_at"))

        if isinstance(published, datetime):
            published = published.date().isoformat()

        return {
            "source_id": self.source_id,
            "organization_id": None,
            "url": vacancy_url,
            "title": title,
            "description": description,
            "published_at": published,
            "text": description,
            "status": "RAW",
        }


    def extract_records(self, *, force: bool = False) -> list[dict]:
        """
        Получить вакансии и вернуть список отдельных документов.

        force=True позволяет повторно запросить данные,
        даже если результат уже был получен ранее.
        """
        if self._records_cache is not None and not force:
            return self._records_cache

        records = []

        for page in range(self.max_pages):
            search_result = self._get_search_page(page)
            vacancies = search_result.get("items", [])

            if not vacancies:
                break

            for vacancy in vacancies:
                vacancy_id = str(vacancy.get("id", ""))

                if not vacancy_id:
                    continue

                if self.fetch_details:
                    payload = self._get_vacancy_details(vacancy_id)
                else:
                    payload = vacancy

                record = self._build_record(payload)

                if self.only_recent:
                    published = self.parse_date(
                        payload.get("published_at")
                    )

                    if not self.is_recent(
                        published,
                        self.MAX_AGE_DAYS,
                    ):
                        continue

                records.append(record)

            total_pages = search_result.get("pages", 0)

            if page + 1 >= total_pages:
                break

        self._records_cache = records
        return records

    def collect(self) -> str:
        """
        Реализация контракта BaseParser.

        Для получения отдельных вакансий используй extract_records().
        Этот метод нужен для совместимости с run() базового класса.
        """
        records = self.extract_records()

        return "\n\n".join(
            record.get("text") or ""
            for record in records
        )