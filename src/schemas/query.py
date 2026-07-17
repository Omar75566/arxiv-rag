from pydantic import BaseModel


class Citation(BaseModel):
    source: str | None = None
    page: int | None = None
    heading: str | None = None
    text: str


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    stream: bool = False
    retrieval_strategy: str = "simple"
    rerank: bool = False
    retrieval_top_k: int = 5
    agent_mode: bool = False
    show_agent_reasoning: bool = False


class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation]
    query_id: str
    agent_reasoning: list[dict] | None = None
