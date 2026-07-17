import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import arxiv
import httpx
from pathlib import Path


@dataclass
class PaperMeta:
    arxiv_id: str
    title: str
    authors: List[str]
    categories: List[str]
    published: Optional[datetime]
    pdf_url: str
    summary: str
    pdf_path: Path

    @classmethod
    def from_arxiv(cls, paper: arxiv.Result, pdf_path: Path) -> "PaperMeta":
        return cls(
            arxiv_id=cls._extract_arxiv_id(paper),
            title=paper.title.strip(),
            authors=[a.name for a in paper.authors],
            categories=paper.categories,
            published=paper.published,
            pdf_url=f"https://arxiv.org/pdf/{cls._extract_arxiv_id(paper)}",
            summary=paper.summary.strip(),
            pdf_path=pdf_path,
        )

    @staticmethod
    def _extract_arxiv_id(paper: arxiv.Result) -> str:
        entry = paper.entry_id
        match = re.match(r"(?:.*/)?(\d+\.\d+|[a-z-]+/\d+)", entry)
        if match:
            return match.group(1)
        return entry.split("/")[-1].split("v")[0]


_ARXIV_ID_RE = re.compile(r"^\d{4}\.\d{4,5}(v\d+)?$|^[a-z-]+\/\d{7}$")


def _is_arxiv_id(query: str) -> bool:
    return bool(_ARXIV_ID_RE.match(query.strip()))


def get_papers(query: str, max_results: int = 3) -> List[arxiv.Result]:
    client = arxiv.Client(
        num_retries=5,
        page_size=100,
    )

    if _is_arxiv_id(query):
        search = arxiv.Search(
            id_list=[query.strip().split("v")[0]],
            max_results=1,
        )
    else:
        time.sleep(3)
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
        )

    results = client.results(search=search)
    return list(results)


def download_pdf(paper: arxiv.Result, dest_dir: Path = Path("data/raw")) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    arxiv_id = PaperMeta._extract_arxiv_id(paper)
    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
    dest = dest_dir / f"{arxiv_id}.pdf"

    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.get(pdf_url, follow_redirects=True)
                response.raise_for_status()
                dest.write_bytes(response.content)
            return dest
        except Exception as exc:
            last_exc = exc
            if attempt < 2:
                wait = 2 ** attempt
                time.sleep(wait)

    raise last_exc  # type: ignore[union-attr]