import logging
import uuid

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from src.agents.graph import run_agent, run_agent_stream
from src.api.feedback_store import feedback_store
from src.ingestion.jobs import job_store
from src.retrieval.engine import RetrievalEngine
from src.schemas.enums.ResponseSignal import ResponseSignal
from src.schemas.feedback import FeedbackRequest
from src.schemas.ingest import IngestRequest, IngestResponse, JobStatusResponse, PaperInfo, PapersResponse
from src.schemas.query import QueryRequest, QueryResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1"
)


@router.get("/")
async def health():
    return {"status": "ok"}


@router.post("/query")
async def query(request: Request, query_request: QueryRequest):
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        engine = RetrievalEngine(
            embedding_client=request.app.embedding_client,
            generation_client=request.app.generation_client,
            vector_client=request.app.vectorDB_client,
            reranker=request.app.state.reranker,
        )
        request.app.state.engine = engine
    query_id = str(uuid.uuid4())

    if query_request.agent_mode:
        agent_kwargs = {
            "query": query_request.query,
            "query_id": query_id,
            "embedding_client": request.app.embedding_client,
            "generation_client": request.app.generation_client,
            "vector_client": request.app.vectorDB_client,
            "reranker": request.app.state.reranker,
        }
        if query_request.stream:
            return StreamingResponse(
                run_agent_stream(**agent_kwargs),
                media_type="application/x-ndjson",
            )
        try:
            result = await run_agent(**agent_kwargs)
            if not query_request.show_agent_reasoning:
                result.agent_reasoning = None
            return result
        except httpx.HTTPStatusError as e:
            logger.exception("LLM service error (agent)")
            return JSONResponse(
                status_code=502,
                content={"signal": "llm_service_error", "detail": str(e)},
            )
        except httpx.TimeoutException:
            logger.exception("LLM service timeout (agent)")
            return JSONResponse(
                status_code=504,
                content={"signal": "llm_service_timeout"},
            )
        except Exception:
            logger.exception("Agent query failed")
            return JSONResponse(
                status_code=500,
                content={"signal": ResponseSignal.EMBEDDING_FAILURE.value},
            )

    kwargs = {
        "query": query_request.query,
        "query_id": query_id,
        "top_k": query_request.top_k,
        "strategy": query_request.retrieval_strategy,
        "rerank": query_request.rerank,
        "retrieval_top_k": query_request.retrieval_top_k,
    }
    if query_request.stream:
        return StreamingResponse(
            engine.query_stream(**kwargs),
            media_type="application/x-ndjson",
        )
    try:
        result = await engine.query(**kwargs)
        return result
    except httpx.HTTPStatusError as e:
        logger.exception("LLM service error")
        return JSONResponse(
            status_code=502,
            content={"signal": "llm_service_error", "detail": str(e)},
        )
    except httpx.TimeoutException:
        logger.exception("LLM service timeout")
        return JSONResponse(
            status_code=504,
            content={"signal": "llm_service_timeout"},
        )
    except Exception:
        logger.exception("Query failed")
        return JSONResponse(
            status_code=500,
            content={"signal": ResponseSignal.EMBEDDING_FAILURE.value},
        )


@router.post("/ingest", response_model=IngestResponse)
async def ingest(body: IngestRequest):
    job_id = job_store.start_job(body.query, body.max_results)
    return IngestResponse(job_id=job_id)


@router.get("/ingest/status/{job_id}", response_model=JobStatusResponse)
async def ingest_status(job_id: str):
    job = job_store.get(job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"error": "job not found"})
    return JobStatusResponse(job_id=job_id, **job)


@router.post("/feedback")
async def feedback(body: FeedbackRequest):
    feedback_store.save(
        query_id=body.query_id,
        rating=body.rating,
        query=body.query,
        answer=body.answer,
        comment=body.comment,
    )
    return {"status": "ok"}


@router.get("/papers", response_model=PapersResponse)
async def list_papers(request: Request):
    vector_store = request.app.state.vector_store
    sources = vector_store.get_unique_sources()
    papers = [PaperInfo(**s) for s in sources]
    return PapersResponse(papers=papers, total=len(papers))


@router.delete("/papers/{arxiv_id}")
async def delete_paper(arxiv_id: str, request: Request):
    vector_store = request.app.state.vector_store
    deleted = vector_store.delete_by_source(arxiv_id)
    return {"status": "deleted", "arxiv_id": arxiv_id, "operation_id": deleted}
