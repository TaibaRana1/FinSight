"""Phase 1 Cause Identification orchestrator: eligibility + change detection."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .change_detection import changes_for_metric, collect_exclusions_summary
from .eligibility import evaluate_company_tracks, evaluate_tier_a
from .metric_dictionary import DEFAULT_COMPANY_TRACKS, metric_dictionary_payload, phase1_canonical_names
from .paths import DERIVED_ROOT
from .stage_b_loader import load_all_rows, validate_stage_b_stats


def run_phase1_pipeline(
    *,
    write_outputs: bool = True,
    output_dir: Path | None = None,
    company_tracks: dict[str, str] | None = None,
    phase_label: str = "cause_identification_phase1",
) -> dict[str, Any]:
    rows = load_all_rows()
    stats = validate_stage_b_stats(rows)

    tracks = dict(company_tracks) if company_tracks is not None else dict(DEFAULT_COMPANY_TRACKS)
    if company_tracks is None:
        company_results = evaluate_tier_a(rows)
    else:
        company_results = evaluate_company_tracks(rows, tracks, include_optional_scope=True)
    change_records = []
    for cre in company_results:
        for mr in cre.metric_results:
            change_records.extend(changes_for_metric(metric_eligibility=mr, observations=rows))

    exclusions = collect_exclusions_summary(company_results)
    # Also count comparative / out-of-scope rows for the evaluated tracks as context.
    tier_companies = set(tracks)
    tier_bases = tracks
    non_current_tier = sum(
        1
        for r in rows
        if r.company_id in tier_companies
        and r.reporting_basis == tier_bases.get(r.company_id)
        and r.standardized_metric_name in phase1_canonical_names()
        and r.period_designation != "current"
    )

    payload: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": phase_label,
        "stage_b_validation": stats,
        "metric_dictionary": metric_dictionary_payload(),
        "default_tracks": tracks,
        "company_eligibility": [c.to_dict() for c in company_results],
        "financial_changes": [c.to_dict() for c in change_records],
        "summary": {
            "companies_evaluated": len(company_results),
            "companies_with_any_eligible_metric": sum(
                1
                for c in company_results
                if c.company_eligibility_status in {"ELIGIBLE", "PARTIALLY_ELIGIBLE"}
            ),
            "companies_fully_eligible_status": [
                c.company_id
                for c in company_results
                if c.company_eligibility_status == "ELIGIBLE"
            ],
            "companies_partially_eligible_status": [
                c.company_id
                for c in company_results
                if c.company_eligibility_status == "PARTIALLY_ELIGIBLE"
            ],
            "supported_metrics": list(phase1_canonical_names()),
            "comparable_change_records": len(change_records),
            "change_records_by_calculation_status": _count_by(
                change_records, key=lambda r: r.calculation_status
            ),
            "exclusion_reason_counts": exclusions,
            "tier_a_phase1_metric_non_current_rows_seen": non_current_tier,
            "company_tracks": tracks,
        },
    }

    if write_outputs:
        out = Path(output_dir) if output_dir else DERIVED_ROOT
        out.mkdir(parents=True, exist_ok=True)
        _write_json(out / "phase1_full_results.json", payload)
        _write_json(
            out / "company_eligibility_results.json",
            {
                "generated_at_utc": payload["generated_at_utc"],
                "default_tracks": payload["default_tracks"],
                "results": payload["company_eligibility"],
            },
        )
        _write_json(
            out / "financial_change_results.json",
            {
                "generated_at_utc": payload["generated_at_utc"],
                "count": len(change_records),
                "changes": payload["financial_changes"],
            },
        )
        _write_json(out / "summary.json", payload["summary"])
        _write_changes_csv(out / "financial_changes.csv", change_records)
        payload["output_dir"] = str(out)

    return payload


def _count_by(items: list, *, key) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items:
        k = key(item)
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_changes_csv(path: Path, records: list) -> None:
    import csv

    fields = [
        "company_id",
        "ticker",
        "financial_year",
        "previous_financial_year",
        "reporting_basis",
        "canonical_metric",
        "previous_value",
        "current_value",
        "absolute_change",
        "percentage_change",
        "change_direction",
        "unit",
        "currency",
        "eligibility_status",
        "comparability_status",
        "evidence_status",
        "calculation_status",
        "previous_observation_id",
        "current_observation_id",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in records:
            d = r.to_dict() if hasattr(r, "to_dict") else asdict(r)
            w.writerow({k: d.get(k) for k in fields})
