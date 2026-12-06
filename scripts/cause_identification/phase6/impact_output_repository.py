"""Write Cause Identification Phase 6 outputs only."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import (
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE3_DERIVED,
    PHASE4_DERIVED,
    PHASE5_DERIVED,
    PHASE6_DERIVED,
)


def write_phase6_outputs(
    payload: dict[str, Any], *, output_dir: Path | None = None
) -> Path:
    out = Path(output_dir) if output_dir else PHASE6_DERIVED
    forbidden = {
        PHASE1_DERIVED.resolve(),
        PHASE2_DERIVED.resolve(),
        PHASE3_DERIVED.resolve(),
        PHASE4_DERIVED.resolve(),
        PHASE5_DERIVED.resolve(),
    }
    if out.resolve() in forbidden:
        raise ValueError("Refusing to write Phase 6 outputs into prior phase directories")
    out.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()

    full = {"generated_at_utc": generated, **payload}
    _json(out / "phase6_full_results.json", full)
    _json(out / "summary.json", {"generated_at_utc": generated, **payload["summary"]})
    _json(out / "coverage_report.json", {"generated_at_utc": generated, **payload["coverage"]})
    _json(
        out / "interpretations.json",
        {
            "generated_at_utc": generated,
            "count": len(payload["interpretations"]),
            "interpretations": payload["interpretations"],
        },
    )

    _csv(out / "interpretations.csv", payload["interpretations"], _INTERP_FIELDS)
    _csv(out / "exclusions.csv", payload["exclusions"], _EXCL_FIELDS)
    _csv(
        out / "validation_checks.csv",
        payload["validation_checks"],
        ["check_id", "check_name", "status", "detail"],
    )
    _csv(
        out / "coverage_summary.csv",
        _coverage_rows(payload["summary"], payload["coverage"]),
        ["key", "value"],
    )
    return out


def _coverage_rows(summary: dict[str, Any], coverage: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for k, v in summary.items():
        if isinstance(v, dict):
            for sk, sv in v.items():
                rows.append({"key": f"summary.{k}.{sk}", "value": str(sv)})
        elif isinstance(v, list):
            rows.append({"key": f"summary.{k}", "value": ",".join(str(x) for x in v)})
        else:
            rows.append({"key": f"summary.{k}", "value": str(v)})
    rows.append(
        {
            "key": "coverage.evidence_completeness",
            "value": json.dumps(coverage.get("evidence_completeness_counts") or {}),
        }
    )
    rows.append(
        {
            "key": "coverage.categories",
            "value": ",".join(coverage.get("all_categories_present") or []),
        }
    )
    return rows


def _json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})


_INTERP_FIELDS = [
    "interpretation_id",
    "rule_id",
    "explanation_id",
    "anomaly_id",
    "change_id",
    "company_id",
    "ticker",
    "reporting_basis",
    "financial_year",
    "previous_financial_year",
    "period_label",
    "target_metric",
    "anomaly_classification",
    "anomaly_score",
    "change_direction",
    "previous_value",
    "current_value",
    "absolute_change",
    "percentage_change",
    "percentage_change_valid",
    "phase5_explanation_classification",
    "phase3_classification",
    "impact_category",
    "impact_severity",
    "severity_reason",
    "observed_facts",
    "historical_comparison",
    "explanation",
    "combined_narrative",
    "supporting_evidence_ids",
    "evidence_completeness",
    "contribution_count",
    "relationship_count",
    "conflict_count",
    "causation_asserted",
    "limitations",
    "currency",
    "unit",
]

_EXCL_FIELDS = [
    "explanation_id",
    "ticker",
    "financial_year",
    "target_metric",
    "exclusion_reason",
]
