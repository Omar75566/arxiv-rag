import asyncio
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from qdrant_client import AsyncQdrantClient

from src.api.routes import router
from src.core.config import settings
from src.core.logging import setup_logging
from src.retrieval.reranker import CrossEncoderReranker
from src.vectorstore.providers.qdrant import QdrantStore


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    app.embedding_client = httpx.AsyncClient(
        base_url=settings.ollama_host,
        timeout=60.0,
    )
    app.generation_client = httpx.AsyncClient(
        base_url=settings.ollama_host,
        timeout=120.0,
    )
    app.vectorDB_client = AsyncQdrantClient(
        location=f"http://{settings.qdrant_host}:{settings.qdrant_port}",
        api_key=settings.qdrant_api_key,
    )
    loop = asyncio.get_running_loop()
    try:
        app.state.reranker = await loop.run_in_executor(None, CrossEncoderReranker)
    except Exception:
        app.state.reranker = None
    app.state.vector_store = QdrantStore()
    try:
        yield
    finally:
        await app.embedding_client.aclose()
        await app.generation_client.aclose()
        await app.vectorDB_client.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    return app


app = create_app()
