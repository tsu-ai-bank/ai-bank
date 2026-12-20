from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class RawDocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    organization: str | None = Field(default=None, min_length=1, max_length=255)
    url: str = Field(min_length=1)
    domain: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1)
    description: str | None = None
    publication_date: date | datetime | None = None
    text: str = Field(min_length=1)
