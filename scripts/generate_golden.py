#!/usr/bin/env python3
"""Generate golden QA dataset from Qdrant chunks using Ollama."""

import asyncio
import json
import logging
from pathlib import Path

import httpx
from qdrant_client import AsyncQdrantClient

from src.core.config import settings
from src.core.logging import setup_logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a helpful assistant that generates question-answer pairs from academic paper excerpts.

Given a text excerpt from a research paper, generate:
1. A natural question that a researcher might ask, which the excerpt answers
2. A concise, accurate answer based ONLY on the information in the excerpt

Return JSON: {"question": "...", "answer": "..."}"""


async def generate_qa(client: httpx.AsyncClient, text: str) -> dict | None:
    response = await client.post(
        "/api/chat",
        json={
            "model": settings.ollama_chat_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Text excerpt:\n\n{text[:1500]}"},
            ],
            "stream": False,
            "format": "json",
        },
        timeout=30.0,
    )
    response.raise_for_status()
    content = response.json()["message"]["content"]
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning("Failed to parse QA from: %s", content[:100])
        return None


async def main() -> None:
    setup_logging()
    qdrant = AsyncQdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
    all_chunks = (await qdrant.scroll(collection_name=settings.collection_name, limit=250))[0]

    good_chunks = []
    seen_sources: set[str] = set()
    for c in all_chunks:
        text = c.payload.get("text", "")
        h = c.payload.get("heading", "")
        source = f"{c.payload['source']}:{c.payload['chunk_index']}"
        if len(text) >= 200 and source not in seen_sources and len(text.split()) >= 20:
            good_chunks.append(c.payload)
            seen_sources.add(source)

    logger.info("Selected %d chunks from %d total", len(good_chunks), len(all_chunks))

    sampled = good_chunks[:20]

    async with httpx.AsyncClient(base_url=settings.ollama_host) as client:
        qa_pairs = []
        for chunk in sampled:
            qa = await generate_qa(client, chunk["text"])
            if qa:
                answer = qa["answer"]
                if isinstance(answer, list):
                    answer = " ".join(str(x) for x in answer)
                record = {
                    "question": qa["question"],
                    "answer": answer,
                    "contexts": [chunk["text"]],
                    "ground_truth": answer,
                    "source": chunk.get("source"),
                    "chunk_index": chunk.get("chunk_index"),
                }
                qa_pairs.append(record)
                logger.info("  Q: %s", qa["question"][:60])
            else:
                logger.warning("  Failed for chunk %s:%s", chunk.get("source"), chunk.get("chunk_index"))

    out_path = Path("data/golden.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        for record in qa_pairs:
            f.write(json.dumps(record) + "\n")

    logger.info("Saved %d QA pairs to %s", len(qa_pairs), out_path)


if __name__ == "__main__":
    asyncio.run(main())
