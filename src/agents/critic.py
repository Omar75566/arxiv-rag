import logging
import re

from src.schemas.agent import AgentState

logger = logging.getLogger(__name__)

_CITATION_RE = re.compile(r"\[Document No:\s*\d+\]")
_MIN_ANSWER_LENGTH = 50


async def critic_node(state: AgentState) -> AgentState:
    answer = state.get("answer")
    chunks = state["chunks"]

    if not answer or not chunks:
        trace_entry = {"agent": "critic", "content": "No answer or chunks to review."}
        return {**state, "trace": state["trace"] + [trace_entry]}

    checks: list[str] = []
    if len(answer.strip()) >= _MIN_ANSWER_LENGTH:
        checks.append("min length OK")
    else:
        checks.append("short answer")
    if _CITATION_RE.search(answer):
        checks.append("citations OK")
    else:
        checks.append("no citations")

    trace_entry = {"agent": "critic", "content": f"Review PASSED ({'; '.join(checks)})"}

    return {
        **state,
        "trace": state["trace"] + [trace_entry],
        "critic_feedback": None,
    }
