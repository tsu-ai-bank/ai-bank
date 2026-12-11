from datetime import datetime
from typing import Optional
import requests
from bs4 import BeautifulSoup


class HHParser(BaseParser):
    API_URL = "https://api.hh.ru/vacancies"

    def __init__(
        self,
        *,
        access_token: Optional[str] = None,
        user_agent: str,
        search_text: str,
        area: int = 1255,
        per_page: int = 20,
        max_pages: int = 2,
        fetch_details: bool = True,
        delay: float = 1.0,
        respect_robots: bool = False,
        only_recent: bool = False,
    ):
        super().__init__(
            url=self.API_URL,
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
        """Извлечь метаданные вакансии."""
        self.title = payload.get("name")

        description_html = payload.get("description") or ""

        soup = BeautifulSoup(description_html, "html.parser")
        self.description = soup.get_text(" ", strip=True)

        published_at = payload.get("published_at")
        self.publication_date = self.parse_date(published_at)

    def _build_record(self, payload: dict) -> dict:
        """Преобразовать вакансию HH в документ."""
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

        employer = payload.get("employer") or {}
        organization_name = employer.get("name")

        return {
            "organization_name": organization_name,
            "url": vacancy_url,
            "title": title,
            "description": description,
            "published_at": published,
            "text": description,
        }

    def extract_records(self, *, force: bool = False) -> list[dict]:
        """
        Получить вакансии и вернуть список документов.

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
        """
        records = self.extract_records()

        return "\n\n".join(
            record.get("text") or ""
            for record in records
        )




import os
from dotenv import load_dotenv

# Загружаем переменные из backend/.env
load_dotenv()

parser = HHParser(
    access_token=os.getenv("HH_ACCESS_TOKEN"),
    user_agent=os.getenv("HH_USER_AGENT"),
    search_text="Python разработчик",
    per_page=10,
    max_pages=1,
    fetch_details=True, # False — быстрее (1 запрос на страницу), True — с полным описанием
)

# Получаем список словарей с вакансиями
vacancies = parser.extract_records()

print(vacancies)
