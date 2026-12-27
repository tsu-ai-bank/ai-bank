import os

from bs4 import BeautifulSoup

from .base_parser import BaseParser


class HHParser(BaseParser):
    API_URL = "https://api.hh.ru/vacancies"

    def __init__(
        self,
        *,
        access_token: str,
        organization: str = "HeadHunter",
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
        if not user_agent or not user_agent.strip():
            raise ValueError(
                "user_agent обязателен: HH требует осмысленный HH-User-Agent"
            )

        if not access_token or not access_token.strip():
            raise ValueError("access_token обязателен: укажите HH_ACCESS_TOKEN в .env")

        super().__init__(
            url=self.API_URL,
            organization=organization,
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
        """Преобразовать вакансию HH в документ (контракт BaseParser.to_dict)."""
        self.extract_metadata(payload)

        title = self.clean_field(self.clean_text(self.title or ""))
        description = self.clean_field(self.clean_text(self.description or ""))

        vacancy_id = str(payload.get("id", "")).strip()
        vacancy_url = f"https://hh.ru/vacancy/{vacancy_id}" if vacancy_id else ""

        published = self.publication_date

        employer = payload.get("employer") or {}
        organization_name = employer.get("name")

        return {
            "organization": organization_name,
            "url": vacancy_url,
            "domain": "hh.ru",
            "title": title,
            "description": description,
            "publication_date": published,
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

                    if self.only_recent:
                        published = self.parse_date(vacancy.get("published_at"))

                        if not self.is_recent(published, self.MAX_AGE_DAYS):
                            continue

                    if self.fetch_details:
                        payload = self._get_vacancy_details(vacancy_id)
                    else:
                        payload = vacancy

                    record = self._build_record(payload)

                    if not (record.get("text") or "").strip():
                        continue

                    records.append(record)

                total_pages = search_result.get("pages", 0)

                if page + 1 >= total_pages:
                    break

            self._records_cache = records
            return records

    def run(self) -> list[dict]:
        """Собрать вакансии и сохранить их в базу."""
        records = self.extract_records()
        self.save(records)
        return records

    def collect(self) -> str:
        """
        Реализация контракта BaseParser.

        Для получения отдельных вакансий используй extract_records().
        """
        records = self.extract_records()

        return "\n\n".join(record.get("text") or "" for record in records)


def run_hh_parser(
    search_text: str = "",
    area: int = 1255,
    max_pages: int = 5,
    only_recent: bool = True,
) -> list[dict]:
    """Точка входа для планировщика задач."""
    user_agent = os.getenv("HH_USER_AGENT")

    if not user_agent or not user_agent.strip():
        raise RuntimeError("HH_USER_AGENT не задан. Укажите его в .env ")

    access_token = os.getenv("HH_ACCESS_TOKEN")

    if not access_token or not access_token.strip():
        raise RuntimeError(
            "HH_ACCESS_TOKEN не задан. Укажите его в .env "
            "(или уберите требование, если поиск работает без авторизации)."
        )

    with HHParser(
        user_agent=user_agent.strip(),
        access_token=access_token,
        search_text=search_text,
        area=area,
        max_pages=max_pages,
        only_recent=only_recent,
    ) as parser:
        return parser.run()
