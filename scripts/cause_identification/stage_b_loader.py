"""Read-only Stage B observation loader for Cause Identification."""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from .metric_dictionary import phase1_canonical_names
from .models import StageBObservation
from .paths import EXPECTED_STAGE_B_ROWS, STAGE_B_OBSERVATIONS


def _truthy_yes(value: str | None) -> bool:
    return (value or "").strip().lower() in {"yes", "y", "true", "1"}


def _parse_int(value: str | None) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(float(str(value).strip()))
    except ValueError:
        return None


def _parse_float(value: str | None) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def _map_row(row: dict[str, str]) -> StageBObservation:
    return StageBObservation(
        observation_id=row.get("observation_id") or "",
        company_id=(row.get("company_id") or "").upper(),
        ticker=(row.get("ticker") or row.get("company_id") or "").upper(),
        financial_year=_parse_int(row.get("financial_year")) or 0,
        reporting_basis=(row.get("reporting_basis") or "").strip().lower(),
        period_designation=(row.get("period_designation") or "").strip().lower(),
        metric_name=row.get("metric_name") or None,
        standardized_metric_name=(row.get("standardized_metric_name") or "").strip(),
        analysis_value_pkr=_parse_float(row.get("analysis_value_pkr")),
        unit=(row.get("unit") or None),
        currency=(row.get("currency") or None),
        is_missing=_truthy_yes(row.get("is_missing")),
        quarantine_flag=(row.get("quarantine_flag") or None),
        availability_status=(row.get("availability_status") or None),
        is_restated_comparative=(row.get("is_restated_comparative") or None),
        source_pdf_relative_path=(row.get("source_pdf_relative_path") or None),
        source_pdf_page_number=_parse_int(row.get("source_pdf_page_number")),
        evidence_ref_id=(row.get("evidence_ref_id") or None),
        validation_status=(row.get("validation_status") or None),
    )


@lru_cache(maxsize=1)
def load_all_rows(path: str | None = None) -> tuple[StageBObservation, ...]:
    csv_path = Path(path) if path else STAGE_B_OBSERVATIONS
    if not csv_path.is_file():
        raise FileNotFoundError(f"Stage B observations not found: {csv_path}")
    out: list[StageBObservation] = []
    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            out.append(_map_row(row))
    return tuple(out)


def validate_stage_b_stats(rows: tuple[StageBObservation, ...] | None = None) -> dict[str, object]:
    """Validate headline Stage B statistics against readiness-audit expectations."""
    rows = rows if rows is not None else load_all_rows()
    metrics = {r.standardized_metric_name for r in rows if r.standardized_metric_name}
    cur = sum(1 for r in rows if r.period_designation == "current")
    cmp_n = sum(1 for r in rows if r.period_designation == "comparative")
    usable_cur = sum(
        1
        for r in rows
        if r.period_designation == "current"
        and r.analysis_value_pkr is not None
        and not r.is_missing
        and not _is_quarantined(r)
    )
    stats = {
        "stage_b_path": str(STAGE_B_OBSERVATIONS),
        "row_count": len(rows),
        "current_period_rows": cur,
        "comparative_period_rows": cmp_n,
        "usable_current_analysis_pkr_rows": usable_cur,
        "standardized_metric_count": len(metrics),
        "expected_row_count": EXPECTED_STAGE_B_ROWS,
        "row_count_matches_expected": len(rows) == EXPECTED_STAGE_B_ROWS,
        "phase1_metrics_present": sorted(
            m for m in phase1_canonical_names() if m in metrics
        ),
        "phase1_metrics_missing_from_stage_b": sorted(
            m for m in phase1_canonical_names() if m not in metrics
        ),
    }
    if len(rows) != EXPECTED_STAGE_B_ROWS:
        raise ValueError(
            f"Stage B row count {len(rows)} != expected {EXPECTED_STAGE_B_ROWS}"
        )
    return stats


def _is_quarantined(obs: StageBObservation) -> bool:
    flag = (obs.quarantine_flag or "no").strip().lower()
    return flag not in {"", "no", "n", "false", "0", "none", "null"}


def is_numerically_usable(obs: StageBObservation) -> tuple[bool, str | None]:
    """Whether an observation may enter YoY arithmetic (evidence is separate)."""
    if obs.period_designation != "current":
        return False, "non_current_period"
    if not obs.company_id:
        return False, "missing_company_id"
    if not obs.reporting_basis:
        return False, "missing_reporting_basis"
    if not obs.financial_year:
        return False, "missing_financial_year"
    if not obs.standardized_metric_name:
        return False, "missing_standardized_metric"
    if obs.is_missing:
        return False, "is_missing"
    if _is_quarantined(obs):
        return False, "quarantined"
    if obs.analysis_value_pkr is None:
        return False, "null_analysis_value_pkr"
    if not obs.currency:
        return False, "missing_currency"
    if (obs.currency or "").upper() != "PKR":
        return False, "non_pkr_currency"
    # analysis_value_pkr is already absolute-PKR normalized by Stage B.
    # The `unit` column often describes the *original* presentation (e.g. thousand)
    # and must not exclude usable analysis values. Do not silently rescale originals.
    return True, None


def evidence_status_for(obs: StageBObservation) -> str:
    has_doc = bool(obs.source_pdf_relative_path)
    has_page = obs.source_pdf_page_number is not None
    if has_doc and has_page:
        return "COMPLETE"
    if has_doc or has_page or obs.evidence_ref_id:
        return "PARTIAL"
    return "MISSING"


def clear_loader_cache() -> None:
    load_all_rows.cache_clear()
