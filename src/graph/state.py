from __future__ import annotations

from typing import TypedDict

from src.types import MangaCandidate, ParsedQuery, RankedCandidate


class GraphState(TypedDict, total=False):
    user_query: str
    parsed_query: ParsedQuery
    raw_results: list[dict]
    candidates: list[MangaCandidate]
    reranked: list[RankedCandidate]
    final_answer: str
    error: str
