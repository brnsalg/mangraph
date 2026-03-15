from __future__ import annotations

from langgraph.graph import END, StateGraph

from src.graph.nodes import (
    final_response_node,
    normalize_results_node,
    parse_query_node,
    rerank_node,
    search_anilist_node,
)
from src.graph.state import GraphState


def build_graph():
    builder = StateGraph(GraphState)

    builder.add_node("parse_query", parse_query_node)
    builder.add_node("search_anilist", search_anilist_node)
    builder.add_node("normalize_results", normalize_results_node)
    builder.add_node("rerank", rerank_node)
    builder.add_node("final_response", final_response_node)

    builder.set_entry_point("parse_query")
    builder.add_edge("parse_query", "search_anilist")
    builder.add_edge("search_anilist", "normalize_results")
    builder.add_edge("normalize_results", "rerank")
    builder.add_edge("rerank", "final_response")
    builder.add_edge("final_response", END)

    return builder.compile()
