"""Experiment D — data and provenance quality evaluation."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from phase10_eval.common import read_csv


def run_experiment_d(root: Path) -> dict[str, Any]:
    p6 = root / "data" / "processed" / "phase6"
    meta = root / "data" / "metadata"
    observations = read_csv(p6 / "financial_observations.csv")
    quality = read_csv(p6 / "data_quality.csv") if (p6 / "data_quality.csv").exists() else []
    companies = read_csv(p6 / "companies.csv")

    rows: list[dict[str, str]] = []

    def add(metric: str, value: str, category: str, detail: str = "") -> None:
        rows.append(
            {
                "metric": metric,
                "value": value,
                "evidence_category": category,
                "detail": detail,
            }
        )

    n = len(observations)
    current = [r for r in observations if r.get("period_designation") == "current"]
    available = [r for r in current if r.get("availability_status") == "available"]
    unit_unknown = [r for r in current if r.get("availability_status") == "unit_unknown"]
    missing = [r for r in current if r.get("is_missing") == "yes" or r.get("availability_status") == "missing"]
    with_page = [r for r in available if str(r.get("source_pdf_page_number") or "").strip()]
    with_file = [r for r in available if str(r.get("source_report_filename") or "").strip()]

    add("total_observations", str(n), "automated_consistency")
    add("current_period_observations", str(len(current)), "automated_consistency")
    add("available_absolute_pkr_current", str(len(available)), "automated_consistency")
    add("unit_unknown_current", str(len(unit_unknown)), "automated_consistency")
    add(
        "available_with_pdf_page",
        str(len(with_page)),
        "automated_consistency",
        f"rate={len(with_page)/len(available):.4f}" if available else "0",
    )
    add(
        "available_with_report_filename",
        str(len(with_file)),
        "automated_consistency",
        f"rate={len(with_file)/len(available):.4f}" if available else "0",
    )

    basis = Counter(r.get("reporting_basis") for r in current)
    for b, c in sorted(basis.items()):
        add(f"current_basis_{b}", str(c), "automated_consistency")

    # Companies coverage
    add("companies_in_catalog", str(len(companies)), "automated_consistency")
    complete = [
        c
        for c in companies
        if "2021" in (c.get("years_with_observations") or "")
        and "2025" in (c.get("years_with_observations") or "")
    ]
    add("companies_with_fy2021_2025_obs_years", str(len(complete)), "automated_consistency")

    # Validation statuses
    val = Counter(r.get("validation_status") for r in observations)
    for k, c in val.most_common(10):
        add(f"validation_status_{k or 'blank'}", str(c), "automated_consistency")

    # Phase 5 spot-check (documented; do not silently change)
    add(
        "phase5_spotcheck_targeted_lookups",
        "15/16",
        "verified_accuracy",
        (
            "From phase5_dataset_quality_summary.md: 15/16 targeted item lookups found; "
            "GATM required unconsolidated (not separate) basis filter — remaining "
            "unresolved mismatch/context is basis-label sensitivity for GATM, not a "
            "silent rewrite of the historical 15/16 result."
        ),
    )
    add(
        "phase5_validation_errors",
        "0",
        "automated_consistency",
        "phase5_dataset_quality_summary.md",
    )
    add(
        "phase5_validation_warnings",
        "400",
        "automated_consistency",
        "includes 391 missing_priority_item warnings",
    )
    add(
        "phase5_annual_pdfs",
        "93",
        "automated_consistency",
        "19/20 companies represented; 17 complete FY2021–2025 local PDFs",
    )

    # Missing priority fields (from observations availability)
    priority = [
        "total_liabilities",
        "trade_receivables",
        "operating_cash_flow",
        "profit_after_tax",
        "equity",
        "capital_expenditure",
        "long_term_borrowings",
    ]
    for metric in priority:
        cur_m = [r for r in current if r.get("metric_name") == metric]
        avail_m = [r for r in cur_m if r.get("availability_status") == "available"]
        add(
            f"metric_coverage_{metric}",
            f"{len(avail_m)}/{len(cur_m)}" if cur_m else "0/0",
            "missing_evidence" if len(avail_m) < len(cur_m) else "automated_consistency",
            "current-period rows",
        )

    # PPE absence
    ppe_like = [
        r
        for r in observations
        if "ppe" in (r.get("metric_name") or "").lower()
        or "depreciation" in (r.get("metric_name") or "").lower()
    ]
    add(
        "ppe_or_depreciation_metric_rows",
        str(len(ppe_like)),
        "missing_evidence",
        "R5 blocked until these fields are extracted",
    )

    # Quality file metrics if present
    for q in quality[:50]:
        # keep compact: only key rows
        pass
    if quality:
        add("phase6_data_quality_rows", str(len(quality)), "automated_consistency")

    add(
        "unverified_extraction_note",
        "majority_of_6209_obs",
        "unverified_extraction",
        (
            "Automated consistency and 15/16 spot-checks do not equal full manual "
            "verification of every observation against PDF face pages."
        ),
    )

    return {"data_quality_evaluation": rows}
