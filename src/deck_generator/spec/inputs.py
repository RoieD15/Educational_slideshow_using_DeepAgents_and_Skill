from __future__ import annotations

from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from deck_generator.const import BRIEF_FILE, SNIPPETS_FILE, SOURCES_FILE
from deck_generator.core import SpecError, ensure, read_json

# The lecture PDF is a local course file, so it is the only source allowed a file:// URL.
_LOCAL_SOURCE_ID = "CLASS"


class Brief(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audience: str
    goals: list[str]
    scenario: str
    language: str
    slide_count: int
    allowed_sources: list[str]


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str
    title: str
    url: str
    type: str
    checked: date
    fact: str

    @field_validator("id", "title", "url", "type", "fact")
    @classmethod
    def _not_empty(cls, value: str) -> str:
        ensure(value, "Empty source field")
        return value

    @model_validator(mode="after")
    def _check_url(self) -> "Source":
        url = urlparse(self.url)
        ensure((url.scheme == "https" and url.netloc) or (url.scheme == "file" and self.id == _LOCAL_SOURCE_ID),
               "Source URL")
        return self


def load_brief(path: Path = BRIEF_FILE) -> Brief:
    return Brief.model_validate(read_json(path))


def load_sources(path: Path = SOURCES_FILE) -> dict[str, Source]:
    items = [Source.model_validate(item) for item in read_json(path)]
    index = {source.id: source for source in items}
    ensure(len(items) == len(index), "Duplicate source")
    return index


def load_snippets(path: Path = SNIPPETS_FILE) -> dict[str, str]:
    snippets = read_json(path)
    if not isinstance(snippets, dict):
        raise SpecError("Snippets file must map names to code")
    return snippets
