from __future__ import annotations

import re
from typing import Any

from src.types import MangaCandidate


_TAG_RE = re.compile(r"<[^>]+>")


def _clean_description(text: str | None) -> str | None:
    if not text:
        return None
    no_html = _TAG_RE.sub("", text)
    return " ".join(no_html.split())


def normalize_media_items(items: list[dict[str, Any]]) -> list[MangaCandidate]:
    normalized: list[MangaCandidate] = []
    for item in items:
        title = item.get("title", {}).get("romaji") or "Sem título"
        normalized.append(
            MangaCandidate(
                id=int(item.get("id")),
                title=title,
                title_english=item.get("title", {}).get("english"),
                format=item.get("format"),
                status=item.get("status"),
                average_score=item.get("averageScore"),
                popularity=item.get("popularity"),
                genres=item.get("genres") or [],
                description=_clean_description(item.get("description")),
                start_year=item.get("startDate", {}).get("year"),
                volumes=item.get("volumes"),
                chapters=item.get("chapters"),
                site_url=item.get("siteUrl"),
            )
        )
    return normalized
