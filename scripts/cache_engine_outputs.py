#!/usr/bin/env python3
"""Cache engine outputs for golden dataset (no ragas imports)."""

import asyncio
import json
import logging
from pathlib import Path

import httpx
from qdrant_client import AsyncQdrantClient

from src.core.config import settings
from src.core.logging import setup_logging
from src.evaluation.metrics import load_golden_dataset
from src.retrieval.engine import RetrievalEngine

logger = logging.getLogger(__name__)


async def main() -> None:
    setup_logging()
    dataset = Path("data/golden.jsonl")
    cache = Path("data/evaluation/engine_outputs.json")

    qa_pairs = load_golden_dataset(dataset)
    logger.info("Loaded %d QA pairs", len(qa_pairs))

    embedding_client = httpx.AsyncClient(base_url=settings.ollama_host, timeout=60.0)
    generation_client = httpx.AsyncClient(base_url=settings.ollama_host, timeout=120.0)
    vector_client = AsyncQdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
    try:
        engine = RetrievalEngine(embedding_client, generation_client, vector_client)

        results = []
        for i, pair in enumerate(qa_pairs):
            question = pair["question"]
            logger.info("[%d/%d] %s", i + 1, len(qa_pairs), question[:60])
            resp = await engine.query(query=question, query_id=f"eval-{i}")
            results.append({
                "question": question,
                "answer": resp.answer,
                "contexts": [c.text for c in resp.citations],
                "ground_truth": pair.get("ground_truth", pair.get("answer", "")),
            })

        cache.parent.mkdir(parents=True, exist_ok=True)
        with open(cache, "w") as f:
            json.dump(results, f, indent=2)
        logger.info("Saved %d outputs to %s", len(results), cache)
    finally:
        await embedding_client.aclose()
        await generation_client.aclose()
        await vector_client.close()


if __name__ == "__main__":
    asyncio.run(main())
