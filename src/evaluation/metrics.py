import json
import logging
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

from datasets import Dataset

from src.core.config import settings

logger = logging.getLogger(__name__)


# ragas 0.4.x eagerly imports ChatVertexAI from the old path
# langchain_community.chat_models.vertexai, which no longer exists.
# Shim the module so ragas can import at module level.
if "langchain_community.chat_models.vertexai" not in sys.modules:
    _mod = ModuleType("langchain_community.chat_models.vertexai")
    _mod.__package__ = "langchain_community.chat_models.vertexai"
    try:
        from langchain_google_vertexai import ChatVertexAI as _ChatVertexAI
        _mod.ChatVertexAI = _ChatVertexAI
    except ImportError:
        logger.warning("langchain-google-vertexai not installed; ragas may fail")
    sys.modules["langchain_community.chat_models.vertexai"] = _mod


def load_golden_dataset(path: Path) -> list[dict[str, Any]]:
    qa_pairs: list[dict[str, Any]] = []
    with open(path) as f:
        for line in f:
            if line.strip():
                qa_pairs.append(json.loads(line))
    return qa_pairs


def build_ragas_dataset(qa_pairs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "question": pair["question"],
            "answer": pair.get("answer", ""),
            "contexts": pair.get("contexts", []),
            "ground_truth": pair.get("ground_truth", ""),
        }
        for pair in qa_pairs
    ]


async def compute_ragas(qa_pairs: list[dict[str, Any]]) -> dict[str, float]:
    from langchain_ollama import ChatOllama, OllamaEmbeddings
    from ragas.evaluation import aevaluate
    from ragas.metrics import (
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )

    records = build_ragas_dataset(qa_pairs)
    dataset = Dataset.from_list(records)

    llm = ChatOllama(model=settings.ollama_chat_model)
    embeddings = OllamaEmbeddings(model=settings.ollama_embed_model)

    result = await aevaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=llm,
        embeddings=embeddings,
    )

    return dict(result._repr_dict)
