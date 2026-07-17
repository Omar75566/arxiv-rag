import json
import logging
import re
from string import Template
from typing import Any, AsyncGenerator

import httpx
from langgraph.graph import END, StateGraph
from qdrant_client import AsyncQdrantClient

from src.agents.analyst import analyst_node
from src.agents.critic import critic_node
from src.agents.researcher import researcher_node
from src.agents.supervisor import supervisor_node
from src.core.config import settings
from src.retrieval.reranker import CrossEncoderReranker
from src.schemas.agent import AgentState
from src.schemas.query import Citation, QueryResponse

logger = logging.getLogger(__name__)

_REFUSAL_PREFIX = "The provided papers do not"

_REFUSAL_PATTERNS = re.compile(
    r"\b(cannot provide|cannot answer|I'm sorry|I apologize|"
    r"not publicly available|as an AI|I cannot|I do not have|"
    r"I don't have|it is not possible|I am not able|"
    r"as a language model|I'm an AI)\b",
    re.IGNORECASE,
)

_SYSTEM_PROMPT = Template("\n".join([
    "You are an AI research assistant specialized in AI/ML papers.",
    "You will be provided with a set of documents associated with the user's query.",
    "Respond based solely on the documents provided.",
    "Ignore documents that are not relevant to the query.",
    "Cite sources inline using [Document No: N] notation.",
    "Be polite, precise, and concise. Avoid unnecessary information.",
    "Respond in the same language as the user's query.",
]))

_DOCUMENT_PROMPT = Template("\n".join([
    "## Document No: $doc_num",
    "### Heading: $doc_heading",
    "### Content: $chunk_text",
]))

_FOOTER_PROMPT = Template("\n".join([
    "INSTRUCTION: Answer ONLY from the documents above.",
    "Cite sources inline using [Document No: N] for every claim.",
    "If the provided documents do not contain information relevant to the question, output the EXACT sentence:",
    "'I cannot answer based on the provided documents.'",
    "Do not make up information, do not apologize, do not refuse in any other way.",
    "",
    "## Question:",
    "$query",
    "",
    "## Answer:",
]))


def _build_documents(chunks: list[dict[str, Any]]) -> str:
    parts = []
    seen_texts: set[str] = set()
    doc_num = 0
    for chunk in chunks:
        text = chunk.get("text", "")
        if text in seen_texts:
            continue
        seen_texts.add(text)
        doc_num += 1
        heading = chunk.get("heading") or "full"
        parts.append(_DOCUMENT_PROMPT.substitute(
            doc_num=doc_num,
            doc_heading=heading,
            chunk_text=text,
        ))
    combined = "\n\n".join(parts)
    if len(combined) > settings.max_context_chars:
        combined = combined[:settings.max_context_chars] + "\n\n[context truncated]"
    return combined


def _build_citations(chunks: list[dict[str, Any]]) -> list[Citation]:
    return [
        Citation(
            source=chunk.get("source"),
            page=chunk.get("page"),
            heading=chunk.get("heading"),
            text=chunk["text"][:200],
        )
        for chunk in chunks
    ]


def _enforce_refusal(answer: str) -> str:
    stripped = answer.strip()
    if len(stripped) < 50:
        if stripped.lower().startswith(_REFUSAL_PREFIX.lower()):
            return stripped.split(".")[0] + "."
        if _REFUSAL_PATTERNS.search(stripped):
            return "The provided papers do not directly answer this question."
    return answer


async def generator_node(state: AgentState) -> AgentState:
    chunks = state["chunks"]
    query = state["query"]

    if not chunks:
        return {
            **state,
            "answer": "The provided papers do not directly answer this question.",
            "citations": [],
        }

    documents = _build_documents(chunks)
    system_msg = _SYSTEM_PROMPT.safe_substitute()
    user_msg = documents + "\n\n" + _FOOTER_PROMPT.substitute(query=query)

    generation_client = state["_generation_client"]
    response = await generation_client.post(
        "/api/chat",
        json={
            "model": state["chat_model"],
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
            "stream": False,
        },
    )
    response.raise_for_status()
    answer = _enforce_refusal(response.json()["message"]["content"])
    citations = _build_citations(chunks)

    trace_entry = {"agent": "generator", "content": "Answer generated from source documents."}
    return {
        **state,
        "answer": answer,
        "citations": citations,
        "trace": state["trace"] + [trace_entry],
    }


def route_by_intent(state: AgentState) -> str:
    return "researcher"


def analyst_router(state: AgentState) -> str:
    return "generator"


def critic_router(state: AgentState) -> str:
    return "__end__"


def skip_critic_if_factual(state: AgentState) -> str:
    if state["intent"] == "factual":
        return "__end__"
    return "critic"


def build_agent_graph() -> StateGraph:
    workflow = StateGraph(AgentState)

    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("researcher", researcher_node)
    workflow.add_node("analyst", analyst_node)
    workflow.add_node("generator", generator_node)
    workflow.add_node("critic", critic_node)

    workflow.set_entry_point("supervisor")
    workflow.add_conditional_edges("supervisor", route_by_intent, ["researcher"])
    workflow.add_edge("researcher", "analyst")
    workflow.add_conditional_edges("analyst", analyst_router, {
        "generator": "generator",
        "__end__": END,
    })
    workflow.add_conditional_edges("generator", skip_critic_if_factual, {
        "critic": "critic",
        "__end__": END,
    })
    workflow.add_conditional_edges("critic", critic_router, {
        "researcher": "researcher",
        "__end__": END,
    })

    return workflow


_graph = build_agent_graph()


async def run_agent(
    query: str,
    query_id: str,
    *,
    embedding_client: httpx.AsyncClient,
    generation_client: httpx.AsyncClient,
    vector_client: AsyncQdrantClient,
    reranker: CrossEncoderReranker | None = None,
) -> QueryResponse:
    initial_state: AgentState = {
        "query": query,
        "query_id": query_id,
        "chat_model": settings.agent_model,
        "intent": "",
        "chunks": [],
        "answer": None,
        "citations": [],
        "trace": [],
        "iteration": 0,
        "critic_feedback": None,
        "_embedding_client": embedding_client,
        "_generation_client": generation_client,
        "_vector_client": vector_client,
        "_reranker": reranker,
    }

    compiled = _graph.compile()
    final_state = await compiled.ainvoke(initial_state)

    return QueryResponse(
        answer=final_state.get("answer") or "The provided papers do not directly answer this question.",
        citations=final_state.get("citations") or [],
        query_id=query_id,
        agent_reasoning=final_state.get("trace", []),
    )


async def run_agent_stream(
    query: str,
    query_id: str,
    *,
    embedding_client: httpx.AsyncClient,
    generation_client: httpx.AsyncClient,
    vector_client: AsyncQdrantClient,
    reranker: CrossEncoderReranker | None = None,
) -> AsyncGenerator[str, None]:
    initial_state: AgentState = {
        "query": query,
        "query_id": query_id,
        "chat_model": settings.agent_model,
        "intent": "",
        "chunks": [],
        "answer": None,
        "citations": [],
        "trace": [],
        "iteration": 0,
        "critic_feedback": None,
        "_embedding_client": embedding_client,
        "_generation_client": generation_client,
        "_vector_client": vector_client,
        "_reranker": reranker,
    }

    yield json.dumps({"type": "meta", "query_id": query_id}) + "\n"

    compiled = _graph.compile()
    prev_trace_len = 0
    _NODE_NAMES = {"supervisor", "researcher", "analyst", "generator", "critic"}

    final_state: AgentState | None = None
    async for event in compiled.astream_events(initial_state, version="v2"):
        if (
            event["event"] == "on_chain_end"
            and event.get("name") in _NODE_NAMES
            and isinstance(event["data"].get("output"), dict)
        ):
            output = event["data"]["output"]
            trace = output.get("trace", [])
            for entry in trace[prev_trace_len:]:
                yield json.dumps({
                    "type": "agent_reasoning",
                    "agent": entry["agent"],
                    "content": entry["content"],
                }) + "\n"
            prev_trace_len = len(trace)
            if output.get("answer") is not None:
                final_state = output

    # Generator's on_chain_end should always fire with answer.
    # Fallback removed: if final_state is None, let the error surface
    # rather than silently re-running the entire graph (which would
    # duplicate LLM calls and trace entries).

    answer = final_state.get("answer")
    if answer:
        yield json.dumps({"type": "token", "content": answer}) + "\n"

    citations = final_state.get("citations") or []
    trace = final_state.get("trace", [])
    yield json.dumps({
        "type": "done",
        "citations": [c.model_dump() for c in citations],
        "query_id": query_id,
        "agent_reasoning": trace,
    }) + "\n"
