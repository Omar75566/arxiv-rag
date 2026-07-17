import asyncio
import logging
import re

from src.core.config import settings
from src.retrieval.reranker import CrossEncoderReranker
from src.schemas.agent import AgentState

logger = logging.getLogger(__name__)

_NOISE_PATTERN = re.compile(r"^[\d\s{},\-.:;!?()]+$")
_RELEVANCE_THRESHOLD = 0.35


def _is_noise(text: str | None) -> bool:
    if not text:
        return True
    stripped = text.strip()
    if len(stripped) < 30:
        return True
    if _NOISE_PATTERN.match(stripped):
        return True
    return False


def _has_meaningful_content(chunks: list[dict]) -> bool:
    if not chunks:
        return False
    meaningful = 0
    for c in chunks:
        text = c.get("text", "")
        if len(text) < 80:
            continue
        words = text.split()
        if not words:
            continue
        upper_words = sum(1 for w in words if w.isupper() and len(w) > 1)
        if upper_words / len(words) > 0.6:
            continue
        meaningful += 1
    return meaningful > 0


async def _embed(state: AgentState, texts: list[str]) -> list[list[float]]:
    client = state["_embedding_client"]
    response = await client.post(
        "/api/embed",
        json={"model": settings.ollama_embed_model, "input": texts},
    )
    response.raise_for_status()
    return response.json()["embeddings"]


async def _search(state: AgentState, query_embedding: list[float], top_k: int) -> list[dict]:
    client = state["_vector_client"]
    results = await client.query_points(
        collection_name=settings.collection_name,
        query=query_embedding,
        limit=top_k,
    )
    return [{**r.payload, "score": r.score} for r in results.points]


async def _rewrite_query(state: AgentState, query: str) -> str:
    client = state["_generation_client"]
    prompt = (
        f"Rewrite the following question to be a standalone, "
        f"search-optimized query for finding relevant research papers. "
        f"Expand acronyms and add context. Return only the rewritten query.\n\n"
        f"Question: {query}"
    )
    response = await client.post(
        "/api/chat",
        json={
            "model": state["chat_model"],
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


async def _hyde(state: AgentState, query: str) -> str:
    client = state["_generation_client"]
    prompt = (
        f"Given the question '{query}', write a 2-3 sentence hypothetical "
        f"passage from a research paper that would answer it. "
        f"Be specific and technical. Return only the passage."
    )
    response = await client.post(
        "/api/chat",
        json={
            "model": state["chat_model"],
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


async def _fusion_search(state: AgentState, query: str, top_k: int) -> list[dict]:
    client = state["_generation_client"]
    prompt = (
        f"Generate 3 different versions of the following question "
        f"for searching research papers. Each version should rephrase the question "
        f"differently. Return one per line, numbered.\n\nQuestion: {query}"
    )
    response = await client.post(
        "/api/chat",
        json={
            "model": state["chat_model"],
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
    )
    response.raise_for_status()
    text = response.json()["message"]["content"]
    variations = [
        line.split(". ", 1)[-1].strip()
        for line in text.strip().split("\n")
        if ". " in line
    ]
    if not variations:
        variations = [query]

    queries = [query] + variations[:2]
    emb_tasks = [_embed(state, [q]) for q in queries]
    embeddings = await asyncio.gather(*emb_tasks)

    search_tasks = [_search(state, emb[0], top_k) for emb in embeddings]
    results_list = await asyncio.gather(*search_tasks)

    all_results = [r for r in results_list if r]
    if not all_results:
        return []

    return _rrf(all_results, top_k)


def _rrf(results_per_query: list[list[dict]], top_k: int, k: int = 60) -> list[dict]:
    scores: dict[int, float] = {}
    docs: dict[int, dict] = {}
    for results in results_per_query:
        for rank, doc in enumerate(results):
            doc_id = id(doc)
            scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank)
            docs[doc_id] = doc
    sorted_ids = sorted(scores, key=scores.get, reverse=True)
    return [docs[i] for i in sorted_ids[:top_k]]


async def researcher_node(state: AgentState) -> AgentState:
    query = state["query"]
    intent = state["intent"]
    top_k = 10

    if intent == "comparative":
        trace_content = "Using direct embedding for comparative query..."
        emb = await _embed(state, [query])
        chunks = await _search(state, emb[0], top_k)
    elif intent == "deep":
        deep_top_k = 25
        trace_content = "Using HyDE + fusion search for deep query..."
        hyde_text = await _hyde(state, query)
        emb = await _embed(state, [hyde_text])
        hyde_chunks = await _search(state, emb[0], deep_top_k)
        fusion_chunks = await _fusion_search(state, query, deep_top_k)
        chunks = _rrf([hyde_chunks, fusion_chunks], deep_top_k)
    else:
        trace_content = "Using query rewriting for factual query..."
        rewritten = await _rewrite_query(state, query)
        emb = await _embed(state, [rewritten])
        chunks = await _search(state, emb[0], top_k)

    chunks = [c for c in chunks if not _is_noise(c.get("text"))]
    chunks = [c for c in chunks if c.get("score", 0) >= _RELEVANCE_THRESHOLD]

    if not chunks or not _has_meaningful_content(chunks):
        trace_content += " No relevant chunks found."
        return {
            **state,
            "chunks": [],
            "trace": state["trace"] + [{"agent": "researcher", "content": trace_content}],
        }

    reranker: CrossEncoderReranker | None = state.get("_reranker")
    if reranker and len(chunks) > 1:
        chunks = await reranker.rerank(query, chunks, top_k=5)
    else:
        chunks = chunks[:5]

    trace_content += f" Found {len(chunks)} relevant chunks."
    return {
        **state,
        "chunks": chunks,
        "trace": state["trace"] + [{"agent": "researcher", "content": trace_content}],
    }
