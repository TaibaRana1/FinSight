"""Read-only access to the annual-report PDFs cited by Stage B.

PDFs are looked up in this order, and nothing is ever copied or extracted to disk:

1. ``<repo>/data/raw/...`` if the folder exists (it is git-ignored and usually absent);
2. the matching member inside ``<repo>/data.zip``, read into memory.

If neither exists the PDF is reported as unavailable. Callers must treat that as
"evidence not checkable", never as "evidence checked".
"""
from __future__ import annotations

import io
import re
import zipfile
from functools import lru_cache
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[2]
ARCHIVE_PATH = REPO_ROOT / "data.zip"
ALLOWED_PREFIX = "data/raw/"


def normalise_relpath(relpath: str) -> str | None:
    """Return a safe posix path under data/raw/, or None if the path is not allowed."""
    if not relpath:
        return None
    text = str(relpath).replace("\\", "/").lstrip("/")
    pure = PurePosixPath(text)
    if any(part in {"..", ""} for part in pure.parts):
        return None
    if not text.startswith(ALLOWED_PREFIX) or pure.suffix.lower() != ".pdf":
        return None
    return str(pure)


@lru_cache(maxsize=1)
def _archive_members(archive_text: str, mtime: float) -> frozenset[str]:
    with zipfile.ZipFile(archive_text) as zf:
        return frozenset(n for n in zf.namelist() if n.lower().endswith(".pdf"))


def archive_members() -> frozenset[str]:
    if not ARCHIVE_PATH.exists():
        return frozenset()
    return _archive_members(str(ARCHIVE_PATH), ARCHIVE_PATH.stat().st_mtime)


def locate(relpath: str) -> str | None:
    """'disk', 'archive' or None."""
    safe = normalise_relpath(relpath)
    if safe is None:
        return None
    if (REPO_ROOT / safe).is_file():
        return "disk"
    if safe in archive_members():
        return "archive"
    return None


def read_pdf_bytes(relpath: str) -> bytes | None:
    safe = normalise_relpath(relpath)
    if safe is None:
        return None
    disk = REPO_ROOT / safe
    if disk.is_file():
        return disk.read_bytes()
    if safe in archive_members():
        with zipfile.ZipFile(ARCHIVE_PATH) as zf:
            return zf.read(safe)
    return None


class PdfTextCache:
    """Page-text extraction with caching (pypdf), for value-on-page checks."""

    def __init__(self) -> None:
        self._readers: dict[str, object] = {}
        self._text: dict[tuple[str, int], str] = {}

    def _reader(self, relpath: str):
        if relpath not in self._readers:
            from pypdf import PdfReader  # local import: optional dependency

            data = read_pdf_bytes(relpath)
            self._readers[relpath] = PdfReader(io.BytesIO(data)) if data is not None else None
        return self._readers[relpath]

    def page_count(self, relpath: str) -> int | None:
        reader = self._reader(relpath)
        return None if reader is None else len(reader.pages)

    def page_text(self, relpath: str, page: int) -> str | None:
        key = (relpath, page)
        if key not in self._text:
            reader = self._reader(relpath)
            if reader is None or page < 1 or page > len(reader.pages):
                return None
            self._text[key] = reader.pages[page - 1].extract_text() or ""
        return self._text[key]


_DIGITS = re.compile(r"\d")


def value_text_on_page(value_text: str | None, page_text: str | None) -> bool | None:
    """True if the printed figure (e.g. '(6,181)' or '104,727,458') occurs on the page.

    None when there is nothing to check. Matching uses the digit sequence with its
    thousands separators, then without separators, so '1,234' matches '1,234' or '1234'.
    """
    if not value_text or page_text is None:
        return None
    core = re.sub(r"[^\d,.]", "", str(value_text)).strip(",.")
    if not core or not _DIGITS.search(core):
        return None
    if core in page_text:
        return True
    squashed_page = re.sub(r"[\s,]", "", page_text)
    squashed_value = core.replace(",", "")
    if len(squashed_value) < 4:
        # Short numbers match too easily to count as evidence.
        return core in page_text
    return squashed_value in squashed_page


_THOUSAND_RE = re.compile(r"thousand|['‘’`´]\s*000|\(000\)|000s", re.I)
_MILLION_RE = re.compile(r"\bmillion\b|\bmn\b|rs\.?\s*m\b", re.I)


def declared_unit(page_text: str | None) -> str | None:
    """Unit the page declares for its amounts: 'thousand', 'million', or None.

    None when the page declares neither or both (ambiguous): such pages are not used to
    contradict Stage B.
    """
    if not page_text:
        return None
    thousand = bool(_THOUSAND_RE.search(page_text))
    million = bool(_MILLION_RE.search(page_text))
    if thousand and not million:
        return "thousand"
    if million and not thousand:
        return "million"
    return None


def value_token_on_page(value_text: str | None, page_text: str | None) -> bool | None:
    """True if the printed figure occurs on the page as a whole number.

    Unlike ``value_text_on_page`` this does not match inside a longer number
    ('6,864,324' is not found in '56,864,324') and does not squash spaces away.
    None when there is nothing to check.
    """
    if not value_text or page_text is None:
        return None
    core = re.sub(r"[^\d,.]", "", str(value_text)).strip(",.")
    if not core or not _DIGITS.search(core):
        return None
    pattern = re.compile(r"(?<![\d,.])" + re.escape(core) + r"(?![\d,]|\.\d)")
    return bool(pattern.search(page_text))
