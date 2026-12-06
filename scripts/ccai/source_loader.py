"""Read-only CSV/JSON loaders for frozen research artefacts."""

from __future__ import annotations

import csv
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .paths import REPO_ROOT
from .readonly_guard import open_research_bytes, open_research_text


def repo_relative(path: Path | str) -> str:
    p = Path(path).resolve()
    try:
        return p.relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with open_research_bytes(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def load_csv(path: Path | str) -> list[dict[str, str]]:
    with open_research_text(path, "r", newline="") as fh:
        return list(csv.DictReader(fh))


def load_json(path: Path | str) -> Any:
    with open_research_text(path, "r") as fh:
        return json.load(fh)


def empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text != "" else None


def parse_optional_float(value: str | None) -> float | None:
    text = empty_to_none(value)
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_optional_int(value: str | None) -> int | None:
    text = empty_to_none(value)
    if text is None:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def parse_yes_no(value: str | None) -> bool | None:
    text = empty_to_none(value)
    if text is None:
        return None
    lowered = text.lower()
    if lowered in {"yes", "true", "1"}:
        return True
    if lowered in {"no", "false", "0"}:
        return False
    return None


@lru_cache(maxsize=32)
def cached_csv(path_str: str) -> tuple[dict[str, str], ...]:
    rows = load_csv(Path(path_str))
    return tuple(rows)


def clear_caches() -> None:
    cached_csv.cache_clear()
