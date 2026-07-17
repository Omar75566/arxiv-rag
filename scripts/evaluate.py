#!/usr/bin/env python3
"""Run RAGAS evaluation over a golden dataset."""

import argparse
import asyncio
import json
import logging
from pathlib import Path

import httpx
from qdrant_client import AsyncQdrantClient

from src.core.config import settings
from src.core.logging import setup_logging
from src.evaluation.metrics import compute_ragas, load_golden_dataset
from src.retrieval.engine import RetrievalEngine

logger = logging.getLogger(__name__)


async def main() -> None:
    setup_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("data/golden.jsonl"))
    parser.add_argument("--strategy", default="simple")
    parser.add_argument("--rerank", action="store_true")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("data/evaluation/results.json"))
    args = parser.parse_args()

    if not args.dataset.exists():
        logger.error("Dataset not found: %s", args.dataset)
        return

    qa_pairs = load_golden_dataset(args.dataset)
    logger.info("Loaded %d QA pairs from %s", len(qa_pairs), args.dataset)

    embedding_client = httpx.AsyncClient(
        base_url=settings.ollama_host,
        timeout=60.0,
    )
    generation_client = httpx.AsyncClient(
        base_url=settings.ollama_host,
        timeout=120.0,
    )
    vector_client = AsyncQdrantClient(
        host=settings.qdrant_host,
        port=settings.qdrant_port,
    )

    try:
        engine = RetrievalEngine(
            embedding_client=embedding_client,
            generation_client=generation_client,
            vector_client=vector_client,
        )

        results = []
        for pair in qa_pairs:
            question = pair["question"]
            logger.info("Q: %s", question[:80])
            try:
                response = await engine.query(
                    query=question,
                    query_id="eval",
                    top_k=args.top_k,
                    strategy=args.strategy,
                    rerank=args.rerank,
                    retrieval_top_k=20,
                )
                contexts = [c.text for c in response.citations] if response.citations else []
                answer = response.answer
                gt = pair.get("ground_truth", pair.get("answer", ""))
                if not isinstance(answer, str):
                    answer = str(answer)
                if not isinstance(gt, str):
                    gt = str(gt)
                record = {
                    "question": question,
                    "answer": answer,
                    "contexts": contexts,
                    "ground_truth": gt,
                }
                results.append(record)
                logger.info("  Answer: %s", response.answer[:80])
            except Exception as e:
                logger.error("  Failed: %s", e)

        if not results:
            logger.warning("No results collected; skipping RAGAS computation.")
            return

        logger.info("Computing RAGAS metrics over %d pairs...", len(results))
        scores = await compute_ragas(results)

        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w") as f:
            json.dump(scores, f, indent=2)

        logger.info("Results saved to %s", args.output)
        for metric, score in scores.items():
            logger.info("  %s: %.4f", metric, score)
    finally:
        await embedding_client.aclose()
        await generation_client.aclose()
        await vector_client.close()


if __name__ == "__main__":
    asyncio.run(main())
