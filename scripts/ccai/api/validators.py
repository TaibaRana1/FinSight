"""Query-parameter validation for CCAI APIs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask import Request

from ..findings_service import CORPUS_PHASE13, CORPUS_PHASE14, CORPUS_PHASE17

VALID_CORPORA = frozenset({CORPUS_PHASE13, CORPUS_PHASE14, CORPUS_PHASE17})
VALID_SORT_ORDER = frozenset({"asc", "desc"})
FINDINGS_SORT_FIELDS = frozenset(
    {"finding_id", "ticker", "year", "severity", "corpus", "finding_type"}
)
OBS_SORT_FIELDS = frozenset({"observation_id", "ticker", "year", "metric", "basis"})
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass
class ValidationError(Exception):
    code: str
    message: str


def _optional_str(req: Request, name: str) -> str | None:
    raw = req.args.get(name)
    if raw is None:
        return None
    text = str(raw).strip()
    return text if text else None


def _optional_bool(req: Request, name: str) -> bool | None:
    raw = _optional_str(req, name)
    if raw is None:
        return None
    lowered = raw.lower()
    if lowered in {"1", "true", "yes"}:
        return True
    if lowered in {"0", "false", "no"}:
        return False
    raise ValidationError("INVALID_PARAMETER", f"Invalid boolean for '{name}'.")


def _optional_int(req: Request, name: str, *, minimum: int | None = None) -> int | None:
    raw = _optional_str(req, name)
    if raw is None:
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValidationError("INVALID_PARAMETER", f"Invalid integer for '{name}'.") from exc
    if minimum is not None and value < minimum:
        raise ValidationError(
            "INVALID_PARAMETER", f"Parameter '{name}' must be >= {minimum}."
        )
    return value


def parse_pagination(req: Request) -> tuple[int, int]:
    page = _optional_int(req, "page", minimum=1) or 1
    page_size = _optional_int(req, "page_size", minimum=1) or DEFAULT_PAGE_SIZE
    if page_size > MAX_PAGE_SIZE:
        raise ValidationError(
            "INVALID_PARAMETER",
            f"page_size must be <= {MAX_PAGE_SIZE}.",
        )
    return page, page_size


def reject_path_params(req: Request) -> None:
    """Block path-like query params that could be used for filesystem access."""
    forbidden = ("path", "file", "filepath", "pdf_path", "absolute_path")
    for name in forbidden:
        if name in req.args:
            raise ValidationError(
                "FORBIDDEN_PARAMETER",
                f"Parameter '{name}' is not allowed.",
            )


def parse_companies_query(req: Request) -> dict[str, Any]:
    reject_path_params(req)
    year = _optional_int(req, "year", minimum=1900)
    # also accept reporting_period alias
    if year is None:
        year = _optional_int(req, "reporting_period", minimum=1900)
    finding_availability = _optional_bool(req, "finding_availability")
    return {
        "industry": _optional_str(req, "industry"),
        "year": year,
        "basis": _optional_str(req, "basis") or _optional_str(req, "reporting_basis"),
        "finding_availability": finding_availability,
    }


def parse_findings_query(req: Request) -> dict[str, Any]:
    reject_path_params(req)
    page, page_size = parse_pagination(req)
    corpus = _optional_str(req, "corpus")
    if corpus is not None and corpus not in VALID_CORPORA:
        raise ValidationError(
            "INVALID_PARAMETER",
            "Invalid corpus. Expected phase13_unified|phase14_peer|phase17_experimental.",
        )
    sort_by = _optional_str(req, "sort_by") or "finding_id"
    if sort_by not in FINDINGS_SORT_FIELDS:
        raise ValidationError(
            "INVALID_PARAMETER",
            f"Invalid sort_by. Expected one of: {', '.join(sorted(FINDINGS_SORT_FIELDS))}.",
        )
    sort_order = (_optional_str(req, "sort_order") or "asc").lower()
    if sort_order not in VALID_SORT_ORDER:
        raise ValidationError("INVALID_PARAMETER", "sort_order must be asc or desc.")
    return {
        "ticker": (_optional_str(req, "ticker") or "").upper() or None,
        "industry": _optional_str(req, "industry"),
        "year": _optional_int(req, "year", minimum=1900),
        "basis": _optional_str(req, "basis") or _optional_str(req, "reporting_basis"),
        "corpus": corpus,
        "finding_type": _optional_str(req, "finding_type"),
        "severity": _optional_str(req, "severity"),
        "experimental": _optional_bool(req, "experimental"),
        "page": page,
        "page_size": page_size,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }


def parse_observations_query(req: Request) -> dict[str, Any]:
    reject_path_params(req)
    page, page_size = parse_pagination(req)
    sort_by = _optional_str(req, "sort_by") or "observation_id"
    if sort_by not in OBS_SORT_FIELDS:
        raise ValidationError(
            "INVALID_PARAMETER",
            f"Invalid sort_by. Expected one of: {', '.join(sorted(OBS_SORT_FIELDS))}.",
        )
    sort_order = (_optional_str(req, "sort_order") or "asc").lower()
    if sort_order not in VALID_SORT_ORDER:
        raise ValidationError("INVALID_PARAMETER", "sort_order must be asc or desc.")
    return {
        "ticker": (_optional_str(req, "ticker") or "").upper() or None,
        "metric": _optional_str(req, "metric"),
        "year": _optional_int(req, "year", minimum=1900),
        "basis": _optional_str(req, "basis") or _optional_str(req, "reporting_basis"),
        "page": page,
        "page_size": page_size,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }


def parse_finding_detail_query(req: Request) -> dict[str, Any]:
    reject_path_params(req)
    corpus = _optional_str(req, "corpus")
    if corpus is not None and corpus not in VALID_CORPORA:
        raise ValidationError(
            "INVALID_PARAMETER",
            "Invalid corpus. Expected phase13_unified|phase14_peer|phase17_experimental.",
        )
    return {"corpus": corpus}
