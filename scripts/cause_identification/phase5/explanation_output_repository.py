"""Write Cause Identification Phase 5 derived outputs only."""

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
)


def write_phase5_outputs(
    payload: dict[str, Any], *, output_dir: Path | None = None
) -> Path:
    out = Path(output_dir) if output_dir else PHASE5_DERIVED
    forbidden = {
        PHASE1_DERIVED.resolve(),
        PHASE2_DERIVED.resolve(),
        PHASE3_DERIVED.resolve(),
        PHASE4_DERIVED.resolve(),
    }
    if out.resolve() in forbidden:
        raise ValueError("Refusing to write Phase 5 outputs into prior phase directories")
    out.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()

    full = {"generated_at_utc": generated, **payload}
    # Drop bulky freeze digests duplication if needed — keep freeze summary only
    _json(out / "phase5_full_results.json", full)
    _json(
        out / "summary.json",
        {"generated_at_utc": generated, **payload["summary"]},
    )

    _csv(out / "explanations.csv", payload["explanations"], _EXPLANATION_FIELDS)
    _csv(out / "explanation_evidence.csv", payload["evidence"], _EVIDENCE_FIELDS)
    _csv(out / "explanation_claims.csv", payload["claims"], _CLAIM_FIELDS)
    _csv(
        out / "explanation_relationships.csv",
        payload["relationships"],
        _RELATIONSHIP_FIELDS,
    )
    _csv(
        out / "explanation_contributions.csv",
        payload["contributions"],
        _CONTRIBUTION_FIELDS,
    )
    _csv(out / "explanation_exclusions.csv", payload["exclusions"], _EXCLUSION_FIELDS)
    _csv(
        out / "explanation_summary.csv",
        _summary_rows(payload["summary"]),
        ["key", "value"],
    )
    _csv(
        out / "validation_checks.csv",
        payload["validation_checks"],
        ["check_id", "check_name", "status", "detail"],
    )

    # JSON companions for nested fields
    _json(
        out / "explanations.json",
        {
            "generated_at_utc": generated,
            "count": len(payload["explanations"]),
            "explanations": payload["explanations"],
        },
    )
    _json(
        out / "explanation_claims.json",
        {
            "generated_at_utc": generated,
            "count": len(payload["claims"]),
            "claims": payload["claims"],
        },
    )
    _json(
        out / "conflicts.json",
        {
            "generated_at_utc": generated,
            "count": len(payload.get("conflicts") or []),
            "conflicts": payload.get("conflicts") or [],
        },
    )
    return out


def _summary_rows(summary: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for k, v in summary.items():
        if isinstance(v, dict):
            for sk, sv in v.items():
                rows.append({"key": f"{k}.{sk}", "value": str(sv)})
        elif isinstance(v, list):
            rows.append({"key": k, "value": ",".join(str(x) for x in v)})
        else:
            rows.append({"key": k, "value": str(v)})
    return rows


def _json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})


_EXPLANATION_FIELDS = [
    "explanation_id",
    "anomaly_id",
    "change_id",
    "company_id",
    "ticker",
    "reporting_basis",
    "financial_year",
    "previous_financial_year",
    "target_metric",
    "anomaly_classification",
    "anomaly_score",
    "change_direction",
    "previous_value",
    "current_value",
    "absolute_change",
    "percentage_change",
    "percentage_change_valid",
    "phase3_classification",
    "phase3_analysis_id",
    "explanation_classification",
    "evidence_strength",
    "classification_reason",
    "narrative",
    "limitations",
    "unresolved_questions",
    "supportive_relationship_count",
    "unsupported_relationship_count",
    "contribution_component_count",
    "claim_count",
    "conflict_count",
    "stage_b_observation_ids",
    "currency",
    "unit",
]

_EVIDENCE_FIELDS = [
    "explanation_id",
    "evidence_id",
    "evidence_source",
    "evidence_type",
    "company_id",
    "financial_year",
    "reporting_basis",
    "metric",
    "classification",
    "notes",
]

_CLAIM_FIELDS = [
    "claim_id",
    "explanation_id",
    "claim_text",
    "claim_classification",
    "supporting_evidence_ids",
    "evidence_type",
    "evidence_strength",
    "contradictory_evidence_ids",
    "limitation_description",
]

_RELATIONSHIP_FIELDS = [
    "explanation_id",
    "relationship_result_id",
    "relationship_id",
    "relationship_name",
    "target_metric",
    "related_metric",
    "classification",
    "evidence_strength",
    "directional_relationship",
    "interpretation",
    "causation_asserted",
    "forbidden_note_preserved",
]

_CONTRIBUTION_FIELDS = [
    "explanation_id",
    "contribution_id",
    "phase3_analysis_id",
    "target_metric",
    "component_metric",
    "signed_contribution",
    "contribution_percentage",
    "contribution_direction",
    "contribution_classification",
    "accounting_identity_id",
    "reconciliation_status",
    "reconciliation_residual",
    "limitation",
]

_EXCLUSION_FIELDS = [
    "anomaly_id",
    "company_id",
    "ticker",
    "financial_year",
    "metric",
    "classification",
    "exclusion_reason",
]
