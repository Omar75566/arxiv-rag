from pydantic import BaseModel, Field


class FeedbackRequest(BaseModel):
    query_id: str
    rating: int = Field(..., ge=-1, le=1)  # 1 = thumbs up, -1 = thumbs down
    query: str = ""
    answer: str = ""
    comment: str | None = None
