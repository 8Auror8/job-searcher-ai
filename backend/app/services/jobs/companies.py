"""Configurable list of target companies (HU-307)."""

import tomllib
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

COMPANIES_FILE = Path(__file__).resolve().parents[2] / "data" / "companies.toml"


class Company(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    platform: Literal["greenhouse", "lever"]
    # The slug becomes part of a URL path, so only safe characters are allowed.
    slug: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")


class _CompanyFile(BaseModel):
    company: list[Company]


@cache
def load_companies(path: Path = COMPANIES_FILE) -> tuple[Company, ...]:
    data = _CompanyFile.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    keys = [(c.platform, c.slug) for c in data.company]
    if len(keys) != len(set(keys)):
        raise ValueError(f"Duplicated company in {path.name}")
    return tuple(data.company)
