import asyncio
import logging
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from src.core.config import settings

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    def __init__(self, model_name: str = settings.cross_encoder_model) -> None:
        logger.info("Loading cross-encoder model %s ...", model_name)
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
        self.model.eval()
        logger.info("Cross-encoder model loaded")

    async def _score_pairs(
        self, pairs: list[tuple[str, str]]
    ) -> list[float]:
        loop = asyncio.get_running_loop()

        def _run() -> list[float]:
            inputs = self.tokenizer(
                pairs,
                padding=True,
                truncation=True,
                return_tensors="pt",
            )
            with torch.no_grad():
                logits = self.model(**inputs).logits
            scores = logits.squeeze(-1).tolist()
            if isinstance(scores, float):
                scores = [scores]
            return scores

        return await loop.run_in_executor(None, _run)

    async def get_scores(
        self, query: str, chunks: list[dict[str, Any]]
    ) -> list[float]:
        pairs = [(query, c["text"][:512]) for c in chunks]
        return await self._score_pairs(pairs)

    async def rerank(
        self,
        query: str,
        chunks: list[dict[str, Any]],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        pairs = [(query, c["text"][:512]) for c in chunks]
        scores = await self._score_pairs(pairs)

        scored = list(zip(scores, chunks))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]
