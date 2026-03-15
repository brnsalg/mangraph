from __future__ import annotations

import re
from urllib.parse import urlparse


def _slug_to_title(slug: str) -> str:
    words = re.split(r"[-_]+", slug)
    cleaned = [w for w in words if w and not w.isdigit()]
    return " ".join(cleaned).strip()


def suggest_manga_terms(query: str, max_results: int = 8) -> list[str]:
    """Busca termos de mangá na web para usar como fallback de consulta."""
    try:
        from duckduckgo_search import DDGS
    except Exception:
        return []

    search_query = f"site:anilist.co/manga {query}"
    terms: list[str] = []
    seen: set[str] = set()

    try:
        with DDGS() as ddgs:
            results = ddgs.text(search_query, max_results=max_results)
            for item in results:
                href = item.get("href") or ""
                parsed = urlparse(href)
                parts = [part for part in parsed.path.split("/") if part]
                if len(parts) >= 3 and parts[0] == "manga":
                    slug_title = _slug_to_title(parts[2])
                    norm = slug_title.lower()
                    if slug_title and norm not in seen:
                        seen.add(norm)
                        terms.append(slug_title)
    except Exception:
        return []

    return terms
