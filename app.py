from __future__ import annotations

import chainlit as cl

from src.graph.workflow import build_graph


graph = build_graph()


@cl.on_chat_start
async def on_chat_start() -> None:
    await cl.Message(
        content=(
            "Oi! Eu sou o Mangraph. Me diga em linguagem natural o tipo de mangá que você quer, "
            "e eu vou recomendar títulos com base na AniList + Ollama."
        )
    ).send()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    try:
        result = await graph.ainvoke({"user_query": message.content})
        answer = result.get("final_answer", "Não consegui gerar resposta.")
    except Exception as exc:  # noqa: BLE001
        answer = f"Ocorreu um erro ao processar sua solicitação: {exc}"

    await cl.Message(content=answer).send()
