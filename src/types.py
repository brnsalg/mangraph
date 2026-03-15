from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ParsedQuery:
    """Estrutura normalizada da intenção do usuário."""

    summary: str
    genres: list[str] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    include_adult: bool = False
    year_from: int | None = None
    year_to: int | None = None
    desired_count: int = 5


@dataclass(slots=True)
class MangaCandidate:
    """Representação normalizada de um manga vindo da AniList."""

    id: int
    title: str
    title_english: str | None
    format: str | None
    status: str | None
    average_score: int | None
    popularity: int | None
    genres: list[str]
    description: str | None
    start_year: int | None
    volumes: int | None
    chapters: int | None
    site_url: str | None


@dataclass(slots=True)
class RankedCandidate:
    """Resultado de reranqueamento pelo LLM."""

    id: int
    rank: int
    score: float
    rationale: str


JSONDict = dict[str, Any]
