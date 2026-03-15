from __future__ import annotations

import json
import re
from dataclasses import asdict
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from src.clients.anilist import AniListClient
from src.config import settings
from src.graph.state import GraphState
from src.prompts import (
    PARSE_QUERY_SYSTEM_PROMPT,
    RERANK_SYSTEM_PROMPT,
)
from src.services.normalize import normalize_media_items
from src.services.web_search import suggest_manga_terms
from src.types import ParsedQuery, RankedCandidate


def _extract_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def _build_llm() -> ChatOllama:
    return ChatOllama(model=settings.ollama_model, base_url=settings.ollama_base_url, temperature=0.2)


def _keyword_terms(text: str) -> list[str]:
    stopwords = {
        "eu",
        "gosto",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "e",
        "tambem",
        "também",
        "quero",
        "tipo",
        "estilo",
        "manga",
        "mangá",
        "mangas",
        "mangás",
        "que",
        "com",
        "sem",
    }
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    tokens = [token for token in cleaned.split() if len(token) >= 4 and token not in stopwords]
    return tokens[:6]


def _build_search_terms(user_query: str, parsed_query: ParsedQuery) -> list[str]:
    terms: list[str] = []
    for value in [parsed_query.summary, user_query]:
        if value and value.strip():
            terms.append(value.strip())
    terms.extend(_keyword_terms(parsed_query.summary))
    terms.extend(_keyword_terms(user_query))

    unique_terms: list[str] = []
    seen: set[str] = set()
    for term in terms:
        norm = term.strip().lower()
        if norm and norm not in seen:
            seen.add(norm)
            unique_terms.append(term.strip())
    return unique_terms[: settings.max_search_terms]


def parse_query_node(state: GraphState) -> GraphState:
    user_query = state.get("user_query", "")
    if settings.fast_mode and len(user_query.split()) <= 8:
        return {
            "parsed_query": ParsedQuery(
                summary=user_query.strip(),
                genres=[],
                themes=[],
                include_adult=False,
                desired_count=5,
            )
        }

    llm = _build_llm()
    response = llm.invoke(
        [
            SystemMessage(content=PARSE_QUERY_SYSTEM_PROMPT),
            HumanMessage(content=f"Consulta: {user_query}"),
        ]
    )
    payload = _extract_json_object(response.content if isinstance(response.content, str) else str(response.content))

    parsed = ParsedQuery(
        summary=str(payload.get("summary") or user_query),
        genres=[str(g) for g in payload.get("genres", []) if str(g).strip()],
        themes=[str(t) for t in payload.get("themes", []) if str(t).strip()],
        include_adult=bool(payload.get("include_adult", False)),
        year_from=payload.get("year_from"),
        year_to=payload.get("year_to"),
        desired_count=max(1, min(10, int(payload.get("desired_count", 5)))),
    )
    return {"parsed_query": parsed}


def search_anilist_node(state: GraphState) -> GraphState:
    parsed_query = state.get("parsed_query")
    user_query = state.get("user_query", "")
    if not parsed_query:
        return {"error": "Falha ao interpretar consulta."}

    client = AniListClient()
    terms = _build_search_terms(user_query=user_query, parsed_query=parsed_query)

    collected: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    errors: list[str] = []

    for term in terms:
        try:
            raw = client.search_manga(parsed_query=parsed_query, search=term, use_genres=True)
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))
            continue
        for item in raw:
            item_id = item.get("id")
            if not isinstance(item_id, int) or item_id in seen_ids:
                continue
            seen_ids.add(item_id)
            collected.append(item)
        if len(collected) >= parsed_query.desired_count * 3:
            break

    # Se o gênero vier mal normalizado/fora do padrão, tentamos sem filtro de gênero.
    if not collected and parsed_query.genres:
        for term in terms:
            try:
                raw = client.search_manga(parsed_query=parsed_query, search=term, use_genres=False)
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))
                continue
            for item in raw:
                item_id = item.get("id")
                if not isinstance(item_id, int) or item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                collected.append(item)
            if len(collected) >= parsed_query.desired_count * 3:
                break

    if not collected and parsed_query.genres:
        try:
            raw = client.search_manga(
                parsed_query=parsed_query,
                search=None,
                use_genres=True,
                use_summary_if_missing=False,
            )
            for item in raw:
                item_id = item.get("id")
                if not isinstance(item_id, int) or item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                collected.append(item)
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))

    if not collected:
        try:
            raw = client.search_manga(parsed_query=parsed_query, search=None, use_genres=False)
            for item in raw:
                item_id = item.get("id")
                if not isinstance(item_id, int) or item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                collected.append(item)
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))

    if not collected and settings.enable_web_fallback:
        web_terms = suggest_manga_terms(user_query, max_results=8)
        for term in web_terms:
            try:
                raw = client.search_manga(parsed_query=parsed_query, search=term, use_genres=False)
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))
                continue
            for item in raw:
                item_id = item.get("id")
                if not isinstance(item_id, int) or item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
                collected.append(item)
            if len(collected) >= parsed_query.desired_count * 3:
                break

    if not collected and errors:
        return {"raw_results": [], "error": "AniList indisponível no momento. Tente novamente em instantes."}

    return {"raw_results": collected}


def normalize_results_node(state: GraphState) -> GraphState:
    raw = state.get("raw_results", [])
    candidates = normalize_media_items(raw)
    return {"candidates": candidates}


def rerank_node(state: GraphState) -> GraphState:
    parsed_query = state.get("parsed_query")
    candidates = state.get("candidates", [])
    if not parsed_query:
        return {"error": "Estado inválido: sem parsed_query."}
    if not candidates:
        return {"reranked": []}

    llm = _build_llm()
    response = llm.invoke(
        [
            SystemMessage(content=RERANK_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    "Consulta estruturada:\n"
                    f"{json.dumps(asdict(parsed_query), ensure_ascii=False)}\n\n"
                    "Candidatos:\n"
                    f"{json.dumps([asdict(c) for c in candidates], ensure_ascii=False)}"
                )
            ),
        ]
    )

    payload = _extract_json_object(response.content if isinstance(response.content, str) else str(response.content))
    ranked_payload = payload.get("ranked", []) if isinstance(payload, dict) else []

    reranked: list[RankedCandidate] = []
    for idx, item in enumerate(ranked_payload, start=1):
        try:
            reranked.append(
                RankedCandidate(
                    id=int(item["id"]),
                    rank=int(item.get("rank", idx)),
                    score=float(item.get("score", 0.5)),
                    rationale=str(item.get("rationale", "Boa aderência ao pedido.")),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue

    if not reranked:
        reranked = [
            RankedCandidate(
                id=c.id,
                rank=i + 1,
                score=max(0.1, 1.0 - i * 0.08),
                rationale="Selecionado por popularidade e similaridade geral.",
            )
            for i, c in enumerate(candidates[: min(5, len(candidates))])
        ]

    return {"reranked": reranked}


def final_response_node(state: GraphState) -> GraphState:
    parsed_query = state.get("parsed_query")
    candidates = {c.id: c for c in state.get("candidates", [])}
    reranked = state.get("reranked", [])

    if state.get("error"):
        return {"final_answer": f"Não consegui processar sua solicitação: {state['error']}"}

    if not parsed_query or not reranked:
        return {
            "final_answer": "Não encontrei resultados suficientes para recomendar agora. Tente detalhar gênero, tema ou faixa de ano."
        }

    top_items = []
    for item in sorted(reranked, key=lambda r: r.rank)[: parsed_query.desired_count]:
        cand = candidates.get(item.id)
        if not cand:
            continue
        top_items.append(
            {
                "rank": item.rank,
                "title": cand.title,
                "title_english": cand.title_english,
                "genres": cand.genres,
                "score": item.score,
                "rationale": item.rationale,
                "site_url": cand.site_url,
                "start_year": cand.start_year,
                "average_score": cand.average_score,
            }
        )

    lines: list[str] = []
    lines.append(f"Entendi seu pedido como: {parsed_query.summary}")
    lines.append("")
    lines.append("Recomendações:")
    for idx, item in enumerate(top_items, start=1):
        genres = ", ".join(item.get("genres", [])[:3]) or "gêneros variados"
        score = item.get("average_score")
        score_txt = f" | nota AniList: {score}" if score is not None else ""
        link = item.get("site_url") or ""
        reason = item.get("rationale", "boa aderência ao seu gosto")
        lines.append(f"{idx}. {item['title']} ({genres}){score_txt}")
        lines.append(f"   Motivo: {reason}")
        if link:
            lines.append(f"   Link: {link}")
    return {"final_answer": "\n".join(lines).strip()}
