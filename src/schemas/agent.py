from typing import Any, NotRequired, TypedDict

import httpx
from qdrant_client import AsyncQdrantClient

from src.retrieval.reranker import CrossEncoderReranker
from src.schemas.query import Citation


class AgentState(TypedDict):
    query: str
    query_id: str
    chat_model: str
    intent: str
    chunks: list[dict[str, Any]]
    answer: str | None
    citations: list[Citation]
    trace: list[dict[str, str]]
    iteration: int
    critic_feedback: str | None
    _generation_client: NotRequired[httpx.AsyncClient]
    _embedding_client: NotRequired[httpx.AsyncClient]
    _vector_client: NotRequired[AsyncQdrantClient]
    _reranker: NotRequired[CrossEncoderReranker | None]
