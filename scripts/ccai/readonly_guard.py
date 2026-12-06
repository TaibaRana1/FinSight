"""Read-only guardrails for frozen Phase 13–19 research artefacts."""

from __future__ import annotations

from pathlib import Path
from typing import IO, Any

from .paths import DERIVED_ROOT, FROZEN_PREFIXES, REPO_ROOT


class ReadOnlyResearchArtefactError(PermissionError):
    """Raised when CCAI code attempts to mutate a frozen research artefact."""


_WRITE_MODES = frozenset({"w", "a", "x", "w+", "a+", "x+", "r+"})


def _normalize(path: Path | str) -> Path:
    return Path(path).expanduser().resolve()


def is_frozen_path(path: Path | str) -> bool:
    """Return True if path is under a frozen research prefix."""
    target = _normalize(path)
    for prefix in FROZEN_PREFIXES:
        try:
            target.relative_to(prefix)
            return True
        except ValueError:
            continue
    return False


def is_derived_path(path: Path | str) -> bool:
    target = _normalize(path)
    try:
        target.relative_to(DERIVED_ROOT)
        return True
    except ValueError:
        return False


def assert_read_allowed(path: Path | str) -> Path:
    """Allow reads of any path; returns normalized path."""
    return _normalize(path)


def assert_path_is_writable_target(path: Path | str) -> Path:
    """Permit writes only under data/ccai/derived/.

    Frozen research artefacts and all other repo paths used as CCAI outputs
    are rejected. Callers writing outside the repo are also rejected for safety.
    """
    target = _normalize(path)
    if is_frozen_path(target):
        raise ReadOnlyResearchArtefactError(
            f"CCAI must not write frozen research artefact: {target}"
        )
    if not is_derived_path(target):
        # Only derived CCAI outputs are writable via this guard.
        try:
            target.relative_to(REPO_ROOT)
            raise ReadOnlyResearchArtefactError(
                "CCAI writes are restricted to data/ccai/derived/; "
                f"refused: {target}"
            )
        except ValueError as exc:
            raise ReadOnlyResearchArtefactError(
                f"CCAI refused write outside repository derived tree: {target}"
            ) from exc
    return target


def _mode_is_write(mode: str) -> bool:
    # Strip binary/text flags (e.g. "wb", "rt+")
    core = mode.replace("b", "").replace("t", "").replace("U", "")
    return core in _WRITE_MODES or "+" in core


def open_research_text(path: Path | str, mode: str = "r", **kwargs: Any) -> IO[str]:
    """Open a text file; write modes against frozen paths are rejected."""
    if _mode_is_write(mode):
        assert_path_is_writable_target(path)
    else:
        assert_read_allowed(path)
    return open(path, mode, encoding=kwargs.pop("encoding", "utf-8"), **kwargs)


def open_research_bytes(path: Path | str, mode: str = "rb", **kwargs: Any) -> IO[bytes]:
    """Open a binary file; write modes against frozen paths are rejected."""
    if _mode_is_write(mode):
        assert_path_is_writable_target(path)
    else:
        assert_read_allowed(path)
    return open(path, mode, **kwargs)


def forbid_write(path: Path | str) -> None:
    """Explicit write ban helper for callers that do not use open_* helpers."""
    assert_path_is_writable_target(path)
