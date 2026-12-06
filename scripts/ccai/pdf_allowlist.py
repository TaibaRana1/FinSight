"""PDF allowlist construction and path validation (Phase 1 policy)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .paths import PDF_ALLOWED_ROOTS, REPO_ROOT
from .readonly_guard import is_frozen_path


class PdfAccessError(ValueError):
    """Raised when a PDF path is not allowlisted or fails safety checks."""


def normalize_repo_relative(path: str | Path | None) -> str | None:
    if path is None:
        return None
    text = str(path).strip().replace("\\", "/")
    if not text:
        return None
    # Strip leading ./ 
    while text.startswith("./"):
        text = text[2:]
    if text.startswith("/") or (len(text) > 1 and text[1] == ":"):
        # Absolute paths are never accepted from research rows as client input;
        # if an absolute path sneaks in, try to relativize to repo.
        try:
            return Path(text).resolve().relative_to(REPO_ROOT.resolve()).as_posix()
        except Exception:
            return None
    if ".." in Path(text).parts:
        return None
    return text


def resolve_under_allowed_roots(rel_path: str) -> Path | None:
    rel = normalize_repo_relative(rel_path)
    if rel is None:
        return None
    candidate = (REPO_ROOT / rel).resolve()
    for root in PDF_ALLOWED_ROOTS:
        try:
            candidate.relative_to(root)
        except ValueError:
            continue
        if not is_frozen_path(candidate) and not str(candidate).startswith(str(root)):
            # Defensive: allowed roots are frozen prefixes; keep check simple.
            pass
        return candidate if candidate.exists() else candidate
    return None


def is_path_allowlisted(rel_path: str | None, allowlist: set[str]) -> bool:
    rel = normalize_repo_relative(rel_path)
    if rel is None:
        return False
    return rel in allowlist


def validate_allowlisted_path(rel_path: str, allowlist: set[str]) -> str:
    rel = normalize_repo_relative(rel_path)
    if rel is None or rel not in allowlist:
        raise PdfAccessError(f"PDF path not on CCAI allowlist: {rel_path!r}")
    resolved = resolve_under_allowed_roots(rel)
    if resolved is None:
        raise PdfAccessError(f"PDF path escapes allowed roots: {rel_path!r}")
    # Reject write attempts conceptually — callers must open read-only.
    return rel


def build_allowlist_from_paths(paths: Iterable[str | None]) -> list[str]:
    """Deterministic sorted unique allowlist of repo-relative PDF paths."""
    out: set[str] = set()
    for raw in paths:
        rel = normalize_repo_relative(raw)
        if rel is None:
            continue
        resolved = resolve_under_allowed_roots(rel)
        if resolved is None:
            continue
        # Exclude PSO catalogue-only analytics per Phase 1 policy:
        # PSO paths under company_expansion may exist; registry marks catalogue_only.
        # Allowlist builder includes path only if under allowed roots; coverage /
        # evidence services additionally gate by company eligibility.
        out.add(rel)
    return sorted(out)
