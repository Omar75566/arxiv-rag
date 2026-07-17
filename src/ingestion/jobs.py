import logging
import threading
import uuid
from pathlib import Path

from src.core.config import settings
from src.ingestion.chunk import chunk_semantic
from src.ingestion.download import download_pdf, get_papers, PaperMeta
from src.ingestion.embed import embed_and_upload
from src.ingestion.parse import extract_text
from src.ingestion.pipeline import _is_suspicious, process_paper_with_meta

logger = logging.getLogger(__name__)

RAW_DIR = Path("data/raw")


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()

    def create(self) -> str:
        job_id = str(uuid.uuid4())
        with self._lock:
            self._jobs[job_id] = {
                "status": "pending",
                "papers_processed": 0,
                "total_chunks": 0,
                "error": None,
            }
        return job_id

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _update(self, job_id: str, **kwargs) -> None:
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(kwargs)

    def run_ingest(self, job_id: str, query: str, max_results: int) -> None:
        self._update(job_id, status="running")
        papers_processed = 0
        total_chunks = 0
        try:
            papers = get_papers(query, max_results=max_results)
            for paper in papers:
                pdf_path = download_pdf(paper, RAW_DIR)
                meta = PaperMeta.from_arxiv(paper, pdf_path)
                arxiv_id = meta.arxiv_id
                logger.info("Processing %s ...", arxiv_id)

                pages = extract_text(pdf_path)
                chunks = chunk_semantic(pages)

                valid_chunks = []
                for c in chunks:
                    if _is_suspicious(c):
                        logger.warning("Skipping suspicious chunk from %s: %r", arxiv_id, c["text"][:60])
                        continue
                    c["source"] = arxiv_id
                    valid_chunks.append(c)

                if not valid_chunks:
                    logger.error("No valid chunks for %s", arxiv_id)
                    continue

                for c in valid_chunks:
                    c["title"] = meta.title
                    c["authors"] = meta.authors
                    c["categories"] = meta.categories
                    c["published"] = meta.published.isoformat() if meta.published else None
                    c["pdf_url"] = meta.pdf_url
                    c["summary"] = meta.summary

                count = embed_and_upload(valid_chunks)
                papers_processed += 1
                total_chunks += count
                self._update(
                    job_id,
                    papers_processed=papers_processed,
                    total_chunks=total_chunks,
                )
                logger.info("Uploaded %d chunks from %s", count, arxiv_id)
            self._update(
                job_id,
                status="completed",
                papers_processed=papers_processed,
                total_chunks=total_chunks,
            )
        except Exception as exc:
            logger.exception("Ingest job %s failed", job_id)
            self._update(
                job_id,
                status="failed",
                papers_processed=papers_processed,
                total_chunks=total_chunks,
                error=str(exc),
            )

    def start_job(self, query: str, max_results: int) -> str:
        job_id = self.create()
        thread = threading.Thread(
            target=self.run_ingest,
            args=(job_id, query, max_results),
            daemon=True,
        )
        thread.start()
        return job_id


job_store = JobStore()
