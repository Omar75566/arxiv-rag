import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

FEEDBACK_DIR = Path("data")
FEEDBACK_FILE = FEEDBACK_DIR / "feedback.jsonl"


class FeedbackStore:
    def __init__(self) -> None:
        FEEDBACK_DIR.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def save(
        self,
        query_id: str,
        rating: int,
        query: str,
        answer: str,
        comment: str | None = None,
    ) -> None:
        record = {
            "query_id": query_id,
            "rating": rating,
            "query": query,
            "answer": answer,
            "comment": comment,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            with open(FEEDBACK_FILE, "a") as f:
                f.write(json.dumps(record) + "\n")
        logger.info("Feedback saved for query %s: rating=%d", query_id, rating)


feedback_store = FeedbackStore()
