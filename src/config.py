from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()

def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
    anilist_endpoint: str = os.getenv("ANILIST_ENDPOINT", "https://graphql.anilist.co")
    anilist_page_size: int = int(os.getenv("ANILIST_PAGE_SIZE", "20"))
    fast_mode: bool = _env_bool("FAST_MODE", True)
    max_search_terms: int = int(os.getenv("MAX_SEARCH_TERMS", "4"))
    enable_web_fallback: bool = _env_bool("ENABLE_WEB_FALLBACK", False)


settings = Settings()
