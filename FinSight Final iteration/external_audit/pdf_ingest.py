"""Extract plain text from uploaded external financial report PDFs."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

FINANCIAL_PAGE_KEYWORDS = (
    "revenue from contracts",
    "revenue from",
    "cost of revenue",
    "statement of profit",
    "profit or loss",
    "consolidated statement",
    "gross profit",
    "profit for the year",
    "financial position",
    "current assets",
    "current liabilities",
    "total equity",
    "debt-to-equity",
    "current ratio",
    "revenue growth",
    "systems limited",
)


def extract_pdf_text(
    path: Path,
    *,
    max_pages: int | None = None,
    max_keep: int = 60,
) -> dict[str, Any]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    total_pages = len(reader.pages)
    limit = total_pages if max_pages is None else min(total_pages, max_pages)

    scored: list[tuple[int, int, str]] = []  # score, page_no, text
    for i in range(limit):
        page_no = i + 1
        text = _normalize_whitespace(reader.pages[i].extract_text() or "")
        if not text:
            continue
        low = text.lower()
        score = 0
        if page_no <= 5:
            score += 5  # cover/company pages
        score += sum(1 for kw in FINANCIAL_PAGE_KEYWORDS if kw in low)
        if score > 0 or page_no <= 3:
            scored.append((score, page_no, text))

    scored.sort(key=lambda t: (-t[0], t[1]))
    selected = sorted(scored[:max_keep], key=lambda t: t[1])

    page_texts = [
        {"page": page_no, "text": text, "char_count": len(text), "score": score}
        for score, page_no, text in selected
    ]
    full_text = "\n\n".join(p["text"] for p in page_texts)
    return {
        "source_path": str(path),
        "source_name": path.name,
        "page_count": total_pages,
        "pages_scanned": limit,
        "pages_read": len(page_texts),
        "char_count": len(full_text),
        "text": full_text,
        "pages": page_texts,
    }


def extract_pdf_bytes(
    data: bytes,
    *,
    filename: str = "upload.pdf",
    max_pages: int | None = None,
    max_keep: int = 60,
) -> dict[str, Any]:
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        result = extract_pdf_text(tmp_path, max_pages=max_pages, max_keep=max_keep)
        result["source_name"] = filename
        result["source_path"] = filename
        return result
    finally:
        tmp_path.unlink(missing_ok=True)


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
