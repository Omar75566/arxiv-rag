import json
import re
from string import Template
from typing import Any

import httpx
from qdrant_client import AsyncQdrantClient

from src.core.config import settings
from src.core.logging import setup_logging
from src.retrieval.reranker import CrossEncoderReranker
from src.schemas.query import Citation, QueryResponse

_NOISE_PATTERN = re.compile(r"^[\d\s{},\-.:;!?()]+$")
_RELEVANCE_THRESHOLD = 0.35
_RELEVANCE_GATE_MIN_SCORE = 0.5

_REFUSAL_PREFIX = "The provided papers do not"
_REFUSAL_PATTERNS = re.compile(
    r"\b(cannot provide|cannot answer|I'm sorry|I apologize|"
    r"not publicly available|as an AI|I cannot|I do not have|"
    r"I don't have|it is not possible|I am not able|"
    r"as a language model|I'm an AI)\b",
    re.IGNORECASE,
)

_SYSTEM_PROMPT = Template("\n".join([
    "You are an AI research assistant specialized in AI/ML papers.",
    "You will be provided with a set of documents associated with the user's query.",
    "Respond based solely on the documents provided.",
    "Ignore documents that are not relevant to the query.",
    "Cite sources inline using [Document No: N] notation.",
    "Be polite, precise, and concise. Avoid unnecessary information.",
    "Respond in the same language as the user's query.",
]))

_DOCUMENT_PROMPT = Template("\n".join([
    "## Document No: $doc_num",
    "### Heading: $doc_heading",
    "### Content: $chunk_text",
]))

_FOOTER_PROMPT = Template("\n".join([
    "INSTRUCTION: Answer ONLY from the documents above.",
    "If no document answers the question, output the EXACT sentence:",
    "'I cannot answer based on the provided documents.'",
    "Do not make up information, do not apologize, do not refuse in any other way.",
    "",
    "## Question:",
    "$query",
    "",
    "## Answer:",
]))


class RetrievalEngine:
    def __init__(
        self,
        embedding_client: httpx.AsyncClient,
        generation_client: httpx.AsyncClient,
        vector_client: AsyncQdrantClient,
        collection_name: str = settings.collection_name,
        embed_model: str = settings.ollama_embed_model,
        chat_model: str = settings.ollama_chat_model,
        reranker: CrossEncoderReranker | None = None,
    ) -> None:
        self._embedding_client = embedding_client
        self._generation_client = generation_client
        self._vector_client: AsyncQdrantClient = vector_client
        self._collection_name = collection_name
        self._embed_model = embed_model
        self._chat_model = chat_model
        self._reranker = reranker

    def _get_reranker(self) -> CrossEncoderReranker | None:
        return self._reranker

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self._embedding_client.post(
            "/api/embed",
            json={"model": self._embed_model, "input": texts},
        )
        response.raise_for_status()
        return response.json()["embeddings"]

    async def search(
        self, query_embedding: list[float], top_k: int
    ) -> list[dict[str, Any]]:
        results = await self._vector_client.query_points(
            collection_name=self._collection_name,
            query=query_embedding,
            limit=top_k,
        )
        return [{**r.payload, "score": r.score} for r in results.points]

    async def _rewrite_query(self, query: str) -> str:
        prompt = (
            f"Rewrite the following question to be a standalone, "
            f"search-optimized query for finding relevant research papers. "
            f"Expand acronyms and add context. Return only the rewritten query.\n\n"
            f"Question: {query}"
        )
        response = await self._generation_client.post(
            "/api/chat",
            json={
                "model": self._chat_model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            },
        )
        response.raise_for_status()
        return response.json()["message"]["content"].strip()

    async def _hyde(self, query: str) -> str:
        prompt = (
            f"Given the question '{query}', write a 2-3 sentence hypothetical "
            f"passage from a research paper that would answer it. "
            f"Be specific and technical. Return only the passage."
        )
        response = await self._generation_client.post(
            "/api/chat",
            json={
                "model": self._chat_model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            },
        )
        response.raise_for_status()
        return response.json()["message"]["content"].strip()

    async def _fusion_search(
        self, query: str, top_k: int, num_variations: int = 3
    ) -> list[dict[str, Any]]:
        prompt = (
            f"Generate {num_variations} different versions of the following question "
            f"for searching research papers. Each version should rephrase the question "
            f"differently. Return one per line, numbered.\n\nQuestion: {query}"
        )
        response = await self._generation_client.post(
            "/api/chat",
            json={
                "model": self._chat_model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            },
        )
        response.raise_for_status()
        text = response.json()["message"]["content"]
        variations = [
            line.split(". ", 1)[-1].strip()
            for line in text.strip().split("\n")
            if ". " in line
        ]
        if not variations:
            variations = [query]

        all_results: list[list[dict[str, Any]]] = []
        for var in [query] + variations[: num_variations - 1]:
            emb = await self.embed([var])
            results = await self.search(emb[0], top_k)
            if results:
                all_results.append(results)

        if not all_results:
            return []

        return self._rrf(all_results, top_k)

    def _rrf(
        self,
        results_per_query: list[list[dict[str, Any]]],
        top_k: int,
        k: int = 60,
    ) -> list[dict[str, Any]]:
        
        scores: dict[int, float] = {}
        docs: dict[int, dict[str, Any]] = {}
        
        for results in results_per_query:
            for rank, doc in enumerate(results):
                doc_id = id(doc)
                scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank)
                docs[doc_id] = doc
        
        sorted_ids = sorted(scores, key=scores.get, reverse=True)
        return [docs[i] for i in sorted_ids[:top_k]]

    def _is_noise(self, text: str | None) -> bool:
        if not text:
            return True
        stripped = text.strip()
        if len(stripped) < 30:
            return True
        if _NOISE_PATTERN.match(stripped):
            return True
        return False

    def _has_meaningful_content(self, chunks: list[dict[str, Any]]) -> bool:
        if not chunks:
            return False
        meaningful = 0
        for c in chunks:
            text = c.get("text", "")
            if len(text) < 80:
                continue
            words = text.split()
            if not words:
                continue
            upper_words = sum(1 for w in words if w.isupper() and len(w) > 1)
            if upper_words / len(words) > 0.6:
                continue
            meaningful += 1
        return meaningful > 0

    async def _retrieve(
        self,
        query: str,
        top_k: int,
        strategy: str,
        rerank: bool = False,
    ) -> list[dict[str, Any]]:
        initial_top_k = top_k * 4 if rerank else top_k

        if strategy == "rewrite":
            rewritten = await self._rewrite_query(query)
            emb = await self.embed([rewritten])
            chunks = await self.search(emb[0], initial_top_k)
        elif strategy == "hyde":
            hypothetical = await self._hyde(query)
            emb = await self.embed([hypothetical])
            chunks = await self.search(emb[0], initial_top_k)
        elif strategy == "fusion":
            chunks = await self._fusion_search(query, initial_top_k)
        else:
            emb = await self.embed([query])
            chunks = await self.search(emb[0], initial_top_k)

        chunks = [c for c in chunks if not self._is_noise(c.get("text"))]
        chunks = [c for c in chunks if c.get("score", 0) >= _RELEVANCE_THRESHOLD]

        if not chunks:
            return []

        if not self._has_meaningful_content(chunks):
            return []

        if rerank and len(chunks) > 1:
            reranker = self._get_reranker()
            if reranker:
                chunks = await reranker.rerank(query, chunks, top_k)

        return chunks[:top_k]

    def _enforce_refusal(self, answer: str) -> str:
        stripped = answer.strip()

        if stripped.lower().startswith(_REFUSAL_PREFIX.lower()):
            first_sentence = stripped.split(".")[0] + "."
            return first_sentence

        if _REFUSAL_PATTERNS.search(stripped) and "[Document No:" not in stripped:
            return "The provided papers do not directly answer this question."

        return answer

    async def _relevance_gate(
        self, query: str, chunks: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        if not chunks:
            return chunks
        reranker = self._get_reranker()
        if reranker is None:
            return chunks
        scores = await reranker.get_scores(query, chunks)
        max_score = max(scores)
        if max_score < _RELEVANCE_GATE_MIN_SCORE:
            return []
        return chunks

    def _build_documents(self, chunks: list[dict[str, Any]]) -> str:
        parts = []
        seen_texts: set[str] = set()
        doc_num = 0
        for chunk in chunks:
            text = chunk.get("text", "")
            if text in seen_texts:
                continue
            seen_texts.add(text)
            doc_num += 1
            heading = chunk.get("heading") or "full"
            parts.append(_DOCUMENT_PROMPT.substitute(
                doc_num=doc_num,
                doc_heading=heading,
                chunk_text=text,
            ))

        combined = "\n\n".join(parts)
        if len(combined) > settings.max_context_chars:
            combined = combined[:settings.max_context_chars] + "\n\n[context truncated]"
        return combined

    def _build_citations(self, chunks: list[dict[str, Any]]) -> list[Citation]:
        return [
            Citation(
                source=chunk.get("source"),
                page=chunk.get("page"),
                heading=chunk.get("heading"),
                text=chunk["text"][:200],
            )
            for chunk in chunks
        ]

    async def generate(
        self, query: str, chunks: list[dict[str, Any]]
    ) -> tuple[str, list[Citation]]:
        documents = self._build_documents(chunks)
        system_msg = _SYSTEM_PROMPT.safe_substitute()
        user_msg = documents + "\n\n" + _FOOTER_PROMPT.substitute(query=query)

        response = await self._generation_client.post(
            "/api/chat",
            json={
                "model": self._chat_model,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": user_msg},
                ],
                "stream": False,
            },
        )
        response.raise_for_status()
        answer = self._enforce_refusal(response.json()["message"]["content"])

        return answer, self._build_citations(chunks)

    async def query(
        self,
        query: str,
        query_id: str,
        top_k: int = 5,
        strategy: str = "simple",
        rerank: bool = False,
        retrieval_top_k: int | None = None,
    ) -> QueryResponse:
        if retrieval_top_k is None:
            retrieval_top_k = top_k
        gate_k = retrieval_top_k * 3
        chunks = await self._retrieve(query, gate_k, strategy, rerank)
        chunks = await self._relevance_gate(query, chunks)
        if not chunks:
            return QueryResponse(
                answer="The provided papers do not directly answer this question.",
                citations=[],
                query_id=query_id,
            )
        chunks = chunks[:retrieval_top_k]
        answer, citations = await self.generate(query, chunks)
        return QueryResponse(answer=answer, citations=citations, query_id=query_id)

    async def query_stream(
        self,
        query: str,
        query_id: str,
        top_k: int = 5,
        strategy: str = "simple",
        rerank: bool = False,
        retrieval_top_k: int | None = None,
    ):
        if retrieval_top_k is None:
            retrieval_top_k = top_k
        yield json.dumps({"type": "meta", "query_id": query_id}) + "\n"

        gate_k = retrieval_top_k * 3
        chunks = await self._retrieve(query, gate_k, strategy, rerank)
        chunks = await self._relevance_gate(query, chunks)
        if not chunks:
            yield json.dumps({"type": "token", "content": "The provided papers do not directly answer this question."}) + "\n"
            yield json.dumps({"type": "done", "citations": [], "query_id": query_id}) + "\n"
            return
        chunks = chunks[:retrieval_top_k]

        documents = self._build_documents(chunks)
        system_msg = _SYSTEM_PROMPT.safe_substitute()
        user_msg = documents + "\n\n" + _FOOTER_PROMPT.substitute(query=query)

        try:
            async with self._generation_client.stream(
                "POST",
                "/api/chat",
                json={
                    "model": self._chat_model,
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": user_msg},
                    ],
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    if data.get("done"):
                        break
                    token = data["message"]["content"]
                    if token:
                        yield json.dumps({"type": "token", "content": token}) + "\n"
        except Exception:
            yield json.dumps({"type": "error", "content": "Generation failed"}) + "\n"
            yield json.dumps({"type": "done", "citations": [], "query_id": query_id}) + "\n"
            return

        citations = self._build_citations(chunks)
        yield (
            json.dumps(
                {
                    "type": "done",
                    "citations": [c.model_dump() for c in citations],
                    "query_id": query_id,
                }
            )
            + "\n"
        )
