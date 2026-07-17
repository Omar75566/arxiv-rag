import logging

from src.schemas.agent import AgentState

logger = logging.getLogger(__name__)

_RELEVANCE_GATE_MIN_SCORE = 0.5


async def analyst_node(state: AgentState) -> AgentState:
    chunks = state["chunks"]
    query = state["query"]

    if not chunks:
        state["trace"].append({"agent": "analyst", "content": "No chunks to analyze."})
        return state

    reranker = state.get("_reranker")
    if reranker:
        scores = await reranker.get_scores(query, chunks)
        scored = list(zip(scores, chunks))
        passed = [(s, c) for s, c in scored if s >= _RELEVANCE_GATE_MIN_SCORE]
        passed.sort(key=lambda x: x[0], reverse=True)
        chunks = [c for _, c in passed]
    else:
        chunks = chunks

    if not chunks:
        trace_entry = {"agent": "analyst", "content": "All chunks filtered out by relevance gate (threshold=0.5)."}
    else:
        trace_entry = {"agent": "analyst", "content": f"Validated {len(chunks)} relevant chunks."}

    return {
        **state,
        "chunks": chunks,
        "trace": state["trace"] + [trace_entry],
    }
