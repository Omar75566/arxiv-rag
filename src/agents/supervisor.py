import logging

from src.schemas.agent import AgentState

logger = logging.getLogger(__name__)

_SUPERVISOR_KEYWORDS: dict[str, list[str]] = {
    "comparative": [
        "compare", "versus", " vs ", "difference", "trade-off",
        "better", "contrast", "similarities", " vs.", "vs ",
    ],
    "deep": [
        "why", "explain", "analyze", "critique", "implications",
        "significance", "limitations", "evaluate", "assess",
    ],
}


async def supervisor_node(state: AgentState) -> AgentState:
    query = state["query"].lower()
    intent = "factual"

    for candidate_intent, keywords in _SUPERVISOR_KEYWORDS.items():
        if any(kw in query for kw in keywords):
            intent = candidate_intent
            break

    trace_entry = {"agent": "supervisor", "content": f"Classified query as: {intent}"}
    return {
        **state,
        "intent": intent,
        "trace": state["trace"] + [trace_entry],
    }
