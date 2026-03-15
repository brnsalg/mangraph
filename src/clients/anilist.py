from __future__ import annotations

import time
import unicodedata
from typing import Any

import requests

from src.config import settings
from src.types import ParsedQuery

ANILIST_SEARCH_QUERY = """
query ($page: Int, $perPage: Int, $search: String, $genreIn: [String], $isAdult: Boolean, $sort: [MediaSort], $type: MediaType) {
  Page(page: $page, perPage: $perPage) {
    media(search: $search, genre_in: $genreIn, isAdult: $isAdult, sort: $sort, type: $type) {
      id
      format
      status
      averageScore
      popularity
      genres
      description(asHtml: false)
      startDate { year }
      volumes
      chapters
      siteUrl
      title {
        romaji
        english
      }
    }
  }
}
""".strip()

ANILIST_GENRES = {
    "Action",
    "Adventure",
    "Comedy",
    "Drama",
    "Ecchi",
    "Fantasy",
    "Hentai",
    "Horror",
    "Mahou Shoujo",
    "Mecha",
    "Music",
    "Mystery",
    "Psychological",
    "Romance",
    "Sci-Fi",
    "Slice of Life",
    "Sports",
    "Supernatural",
    "Thriller",
}

PT_GENRE_MAP = {
    "acao": "Action",
    "ação": "Action",
    "aventura": "Adventure",
    "comedia": "Comedy",
    "comédia": "Comedy",
    "drama": "Drama",
    "ecchi": "Ecchi",
    "fantasia": "Fantasy",
    "hentai": "Hentai",
    "terror": "Horror",
    "horror": "Horror",
    "magical girl": "Mahou Shoujo",
    "mecha": "Mecha",
    "musica": "Music",
    "música": "Music",
    "misterio": "Mystery",
    "mistério": "Mystery",
    "psicologico": "Psychological",
    "psicológico": "Psychological",
    "romance": "Romance",
    "ficcao cientifica": "Sci-Fi",
    "ficção científica": "Sci-Fi",
    "slice of life": "Slice of Life",
    "esportes": "Sports",
    "sobrenatural": "Supernatural",
    "thriller": "Thriller",
}


def _normalize_text(value: str) -> str:
    nfkd = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).strip().lower()


def _normalize_genres(genres: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_genre in genres:
        cleaned = raw_genre.strip()
        if not cleaned:
            continue
        mapped = PT_GENRE_MAP.get(_normalize_text(cleaned), cleaned.title())
        if mapped in ANILIST_GENRES and mapped not in seen:
            seen.add(mapped)
            normalized.append(mapped)
    return normalized


class AniListClient:
    def __init__(self, endpoint: str | None = None, timeout_seconds: int = 20) -> None:
        self.endpoint = endpoint or settings.anilist_endpoint
        self.timeout_seconds = timeout_seconds

    def _execute_query(self, variables: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                resp = requests.post(
                    self.endpoint,
                    json={"query": ANILIST_SEARCH_QUERY, "variables": variables},
                    timeout=self.timeout_seconds,
                    headers={"User-Agent": "mangraph/1.0"},
                )
                if resp.status_code >= 500:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                payload = resp.json()
                if "errors" in payload:
                    raise RuntimeError(f"AniList retornou erro: {payload['errors']}")
                return payload
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                last_error = exc
                time.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"Falha na consulta AniList após retries: {last_error}")

    def search_manga(
        self,
        parsed_query: ParsedQuery,
        page: int = 1,
        search: str | None = None,
        use_genres: bool = True,
        use_summary_if_missing: bool = True,
    ) -> list[dict[str, Any]]:
        normalized_genres = _normalize_genres(parsed_query.genres) if use_genres else []
        search_value = parsed_query.summary if search is None and use_summary_if_missing else search
        variables = {
            "page": page,
            "perPage": settings.anilist_page_size,
            "search": search_value,
            "genreIn": normalized_genres or None,
            "isAdult": parsed_query.include_adult,
            "sort": ["SCORE_DESC", "POPULARITY_DESC"],
            "type": "MANGA",
        }
        payload = self._execute_query(variables)
        return payload.get("data", {}).get("Page", {}).get("media", [])
