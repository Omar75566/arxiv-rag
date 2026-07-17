from typing import Any

import httpx

from src.core.config import settings
from src.vectorstore import QdrantStore


def embed_texts(texts: list[str], batch_size: int = 50) -> list[list[float]]:
    all_embeddings: list[list[float]] = []
    with httpx.Client(timeout=60.0) as client:
        for batch_start in range(0, len(texts), batch_size):
            batch = texts[batch_start : batch_start + batch_size]
            response = client.post(
                f"{settings.ollama_host}/api/embed",
                json={"model": settings.ollama_embed_model, "input": batch},
            )
            response.raise_for_status()
            all_embeddings.extend(response.json()["embeddings"])
    return all_embeddings


def embed_and_upload(chunks: list[dict[str, Any]]) -> int:
    texts = [c["text"] for c in chunks]
    embeddings = embed_texts(texts)
    store = QdrantStore()
    return store.upsert(chunks, embeddings)
