from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class IngestRequest(BaseModel):
    query: str
    max_results: int = 3


class IngestResponse(BaseModel):
    job_id: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    papers_processed: int = 0
    total_chunks: int = 0
    error: str | None = None


class PaperInfo(BaseModel):
    arxiv_id: str
    title: str | None = None
    authors: List[str] | None = None
    categories: List[str] | None = None
    published: str | None = None
    pdf_url: str | None = None
    summary: str | None = None
    chunk_count: int = 0


class PapersResponse(BaseModel):
    papers: List[PaperInfo]
    total: int
