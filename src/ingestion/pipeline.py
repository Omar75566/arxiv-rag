import logging
import re
from pathlib import Path
from typing import Any, Dict

from src.core.config import settings
from src.ingestion.chunk import _AUTHOR_REF_LINE, chunk_semantic
from src.ingestion.embed import embed_and_upload
from src.ingestion.parse import extract_text
from src.ingestion.download import PaperMeta, get_papers, download_pdf

logger = logging.getLogger(__name__)

_NOISE_PATTERN = re.compile(r"^[\d\s{},\-.:;!?()]+$")


def _is_suspicious(chunk: dict) -> bool:
    text = chunk.get("text", "")
    if len(text) < 30:
        return True
    if _NOISE_PATTERN.match(text.strip()):
        return True
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        ref_lines = sum(1 for l in lines if _AUTHOR_REF_LINE.search(l))
        if ref_lines / len(lines) > 0.10:
            return True
    return False


def process_paper(pdf_path: Path) -> int:
    """Process a single PDF file and return chunk count."""
    arxiv_id = pdf_path.stem
    logger.info("Processing %s ...", arxiv_id)

    pages = extract_text(pdf_path)
    chunks = chunk_semantic(pages)

    valid_chunks = []
    skipped = 0
    for c in chunks:
        if _is_suspicious(c):
            skipped += 1
            logger.warning("Skipping suspicious chunk from %s: %r", arxiv_id, c["text"][:60])
            continue
        c["source"] = arxiv_id
        valid_chunks.append(c)

    if not valid_chunks:
        logger.error("No valid chunks for %s (skipped %d)", arxiv_id, skipped)
        return 0

    count = embed_and_upload(valid_chunks)
    logger.info("Uploaded %d chunks from %s (skipped %d)", count, arxiv_id, skipped)
    return count


def process_paper_with_meta(pdf_path: Path, meta: PaperMeta) -> int:
    """Process a PDF with its metadata, enriching chunks with paper info."""
    arxiv_id = meta.arxiv_id
    logger.info("Processing %s (%s) ...", arxiv_id, meta.title)

    pages = extract_text(pdf_path)
    chunks = chunk_semantic(pages)

    valid_chunks = []
    skipped = 0
    for c in chunks:
        if _is_suspicious(c):
            skipped += 1
            logger.warning("Skipping suspicious chunk from %s: %r", arxiv_id, c["text"][:60])
            continue
        c["source"] = arxiv_id
        c["title"] = meta.title
        c["authors"] = meta.authors
        c["categories"] = meta.categories
        c["published"] = meta.published.isoformat() if meta.published else None
        c["pdf_url"] = meta.pdf_url
        c["summary"] = meta.summary
        valid_chunks.append(c)

    if not valid_chunks:
        logger.error("No valid chunks for %s (skipped %d)", arxiv_id, skipped)
        return 0

    count = embed_and_upload(valid_chunks)
    logger.info("Uploaded %d chunks from %s (skipped %d)", count, arxiv_id, skipped)
    return count


async def ingest_from_query(query: str, max_results: int = 3) -> dict:
    """Full ingestion pipeline: search, download, process, embed."""
    papers = get_papers(query, max_results)
    results = {"papers_processed": 0, "total_chunks": 0, "errors": []}

    for paper in papers:
        try:
            pdf_path = download_pdf(paper)
            meta = PaperMeta.from_arxiv(paper, pdf_path)
            count = process_paper_with_meta(pdf_path, meta)
            results["papers_processed"] += 1
            results["total_chunks"] += count
        except Exception as e:
            logger.exception("Failed to process paper")
            results["errors"].append(str(e))

    return results
