import hashlib
from typing import Any, Dict, List

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

from src.core.config import settings
from src.vectorstore.base import VectorStore


class QdrantStore(VectorStore):
    def __init__(
        self,
        host: str = settings.qdrant_host,
        port: int = settings.qdrant_port,
        collection_name: str = settings.collection_name,
    ) -> None:
        self.client = QdrantClient(
            url=f"http://{host}:{port}",
            api_key=settings.qdrant_api_key,
        )
        self.collection_name = collection_name
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        names = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in names:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=settings.embedding_dim,
                    distance=Distance.COSINE,
                ),
            )

    def _chunk_id(self, chunk: Dict[str, Any]) -> int:
        source = chunk.get("source", "unknown")
        idx = chunk.get("chunk_index", 0)
        digest = hashlib.md5(f"{source}:{idx}".encode()).hexdigest()
        return int(digest[:16], 16)

    def upsert(self, chunks: List[Dict[str, Any]], embeddings: List[List[float]]) -> int:
        points = [
            PointStruct(id=self._chunk_id(chunk), vector=emb, payload=chunk)
            for chunk, emb in zip(chunks, embeddings)
        ]
        for batch_start in range(0, len(points), 256):
            batch = points[batch_start : batch_start + 256]
            self.client.upsert(collection_name=self.collection_name, points=batch)
        return len(points)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        **kwargs: Any,
    ) -> List[Dict[str, Any]]:
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_embedding,
            limit=top_k,
        )
        return [r.payload for r in results.points]

    def count(self) -> int:
        return self.client.count(collection_name=self.collection_name).count

    def get_unique_sources(self) -> List[Dict[str, Any]]:
        """Return list of unique paper sources with metadata and chunk counts."""
        sources: Dict[str, Dict[str, Any]] = {}
        offset = None
        limit = 1000

        while True:
            results, next_offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=limit,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for point in results:
                payload = point.payload or {}
                source = payload.get("source", "unknown")
                if source not in sources:
                    sources[source] = {
                        "arxiv_id": source,
                        "title": payload.get("title"),
                        "authors": payload.get("authors"),
                        "categories": payload.get("categories"),
                        "published": payload.get("published"),
                        "pdf_url": payload.get("pdf_url"),
                        "summary": payload.get("summary"),
                        "chunk_count": 0,
                    }
                sources[source]["chunk_count"] += 1
            if next_offset is None:
                break
            offset = next_offset

        return list(sources.values())

    def delete_by_source(self, source: str) -> int:
        """Delete all chunks for a given source. Returns number of deleted points."""
        result = self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[FieldCondition(key="source", match=MatchValue(value=source))]
            ),
        )
        return result.operation_id
