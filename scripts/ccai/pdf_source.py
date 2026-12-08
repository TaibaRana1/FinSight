"""Read-only access to the annual-report PDFs cited by CCAI evidence.

Paths are accepted only when they are on the CCAI PDF allowlist
(``data/ccai/derived/pdf_allowlist_v1.json``). Bytes come from the shared Stage B reader
(``FinSight Final iteration/data_ingestion/pdf_evidence.py``): ``data/raw`` on disk, or the
matching member of ``data.zip`` read in memory. Nothing is copied or extracted.
"""

from __future__ import annotations

import sys
from urllib.parse import quote

from .paths import REPO_ROOT
from .pdf_allowlist import PdfAccessError, validate_allowlisted_path

_INGESTION = REPO_ROOT / "FinSight Final iteration" / "data_ingestion"


def _pdf_evidence():
    path = str(_INGESTION)
    if path not in sys.path:
        sys.path.insert(0, path)
    import pdf_evidence  # noqa: WPS433 - shared Stage B PDF reader

    return pdf_evidence


def pdf_available(rel_path: str | None) -> bool:
    """Whether the PDF can be served on this machine (disk or data.zip)."""
    if not rel_path:
        return False
    try:
        return _pdf_evidence().locate(rel_path) is not None
    except Exception:  # noqa: BLE001 - a broken archive means "not available"
        return False


def pdf_url(rel_path: str | None, page) -> str | None:
    if not rel_path:
        return None
    url = "/api/ccai/source-pdf?path=" + quote(str(rel_path).replace("\\", "/"), safe="/")
    try:
        page_no = int(page)
    except (TypeError, ValueError):
        page_no = None
    return url + (f"#page={page_no}" if page_no else "")


def read_allowlisted_pdf(rel_path: str, allowlist: set[str]) -> tuple[str, bytes | None]:
    """(validated relpath, bytes or None). Raises PdfAccessError if not allowlisted."""
    rel = validate_allowlisted_path(rel_path, allowlist)
    try:
        data = _pdf_evidence().read_pdf_bytes(rel)
    except Exception:  # noqa: BLE001
        data = None
    return rel, data


__all__ = ["PdfAccessError", "pdf_available", "pdf_url", "read_allowlisted_pdf"]
