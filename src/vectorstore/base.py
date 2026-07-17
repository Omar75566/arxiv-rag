from abc import ABC, abstractmethod
from typing import Any


class VectorStore(ABC):
    @abstractmethod
    def upsert(self, chunks: list[dict[str, Any]], embeddings: list[list[float]]) -> int:
        ...

    @abstractmethod
    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def count(self) -> int:
        ...
