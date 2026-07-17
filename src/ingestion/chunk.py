import re
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

_MIN_CONTENT_LENGTH = 50

_REFERENCES_HEADINGS = re.compile(
    r"^(references|bibliography|works cited|further reading)",
    re.IGNORECASE,
)

_CITATION_LINE = re.compile(
    r"^\[\d+\]|^arXiv:\S+|^\d+\.\s+[A-Z][a-z]+.*et al\.|^\s*\[?\d{4}\]?\s*[A-Z]",
)

_AUTHOR_REF_LINE = re.compile(
    r"[A-Z]\.,\s*[A-Z]|[A-Z]\.\s+[A-Z]"
)


def _is_references_section(heading: str) -> bool:
    return bool(_REFERENCES_HEADINGS.match(heading.strip()))


def _strip_citation_lines(text: str) -> str:
    lines = text.split("\n")
    cleaned = [l for l in lines if not _CITATION_LINE.match(l.strip())]
    return "\n".join(cleaned)


_REF_WINDOW_SIZE = 10
_REF_WINDOW_THRESHOLD = 0.25


def _is_ref_line(line: str) -> bool:
    return bool(_AUTHOR_REF_LINE.search(line.strip()))


def _strip_reference_blocks(text: str) -> str:
    lines = text.split("\n")
    if not lines:
        return text
    is_ref = [_is_ref_line(l) for l in lines]
    
    keep = [True] * len(lines)
    
    # sliding window: mark for removal any window where ref density exceeds threshold
    for i in range(len(lines)):
        start = max(0, i - _REF_WINDOW_SIZE + 1)
        end = min(len(lines), i + _REF_WINDOW_SIZE)
        window = is_ref[start:end]
        if sum(window) / len(window) > _REF_WINDOW_THRESHOLD:
            keep[i] = False

    return "\n".join(l for k, l in zip(keep, lines) if k)


def chunk_text(
    text: str,
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> list[dict[str, Any]]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ".", " ", ""],
    )
    chunks = splitter.split_text(text)
    return [
        {"text": chunk, "chunk_index": i, "start_char": None, "end_char": None}
        for i, chunk in enumerate(chunks)
    ]


_SECTION_PATTERN = re.compile(
    r"^(?:(?:[A-Z][A-Z\s]{2,})|(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)|(?:\d+(?:\.\d+)*\s+[A-Z]\w+))\s*$",
    re.MULTILINE,
)


def chunk_semantic(
    pages: list[dict[str, Any]],
    max_chunk_size: int = 1024,
    chunk_overlap: int = 64,
) -> list[dict[str, Any]]:
    full_text = "\n".join(p["text"] for p in pages)

    matches = list(_SECTION_PATTERN.finditer(full_text))
    boundaries = [m.start() for m in matches]

    if not boundaries:
        sections = [{"heading": "full", "body": full_text}]
    else:
        sections = []
        for i, start in enumerate(boundaries):
            end = boundaries[i + 1] if i + 1 < len(boundaries) else len(full_text)
            heading = full_text[start:end].strip().split("\n")[0].strip()
            body = full_text[start:end]
            if _is_references_section(heading):
                continue
            sections.append({"heading": heading, "body": body})

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ".", " ", ""],
    )

    chunks: list[dict[str, Any]] = []
    for sec in sections:
        body = _strip_reference_blocks(sec["body"])
        body = _strip_citation_lines(body)
        split_texts = splitter.split_text(body)
        page_num = _find_page_for_offset(full_text, sec["body"], pages, known_offset=start)
        for i, chunk_text in enumerate(split_texts):
            if len(chunk_text) < _MIN_CONTENT_LENGTH:
                continue
            chunks.append({
                "text": chunk_text,
                "heading": sec["heading"],
                "page": page_num,
                "chunk_index": len(chunks),
            })

    return chunks


def _find_page_for_offset(
    full_text: str,
    section_text: str,
    pages: list[dict[str, Any]],
    known_offset: int | None = None,
) -> int | None:
    if known_offset is not None:
        offset = known_offset
    else:
        offset = full_text.find(section_text[:80])
    if offset == -1:
        return None
    running_len = 0
    for p in pages:
        running_len += len(p["text"])
        if offset <= running_len:
            return p["page"]
    return None
