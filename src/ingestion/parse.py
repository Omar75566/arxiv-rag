import re
from pathlib import Path

import fitz


_HEADER_FOOTER_PATTERN = re.compile(
    r"^(?:\d{1,4}\s*$|arxiv|https?://|@|copyright|all rights reserved)",
    re.IGNORECASE,
)
_SHORT_LINE_THRESHOLD = 3


def _clean_page_text(text: str, page_num: int) -> str:
    lines = text.split("\n")
    cleaned: list[str] = []
    seen_lines: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if len(stripped) <= _SHORT_LINE_THRESHOLD:
            continue
        if stripped.isdigit():
            continue
        if _HEADER_FOOTER_PATTERN.match(stripped):
            continue
        if stripped in seen_lines:
            continue
        seen_lines.add(stripped)
        cleaned.append(stripped)
    return "\n".join(cleaned)


def extract_text(pdf_path: Path) -> list[dict]:
    results: list[dict] = []
    doc = fitz.open(pdf_path)
    for i, page in enumerate(doc, start=1):
        text = page.get_text()
        text = _clean_page_text(text, i)
        results.append({"page": i, "text": text})
    return results


def extract_text_flat(pdf_path: Path) -> str:
    pages = extract_text(pdf_path)
    return "\n".join(p["text"] for p in pages)
