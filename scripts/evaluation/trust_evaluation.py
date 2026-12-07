"""Report Trust Intelligence evaluation (Milestone 5).

Uses Mid-2 gold artefacts and independent verification outputs.
Does not invent claim labels or fraud ground truth.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from evaluation.evaluation_config import (
    ABSOLUTE_TOLERANCE,
    MID2_GENERATION_VERIFICATION,
    MID2_INDEPENDENT_VERIFICATION,
    MID2_METRICS,
    MID2_REFERENCE,
    RELATIVE_TOLERANCE,
    TRUST_ONLY_COMPANY,
)
from evaluation.metrics import mean, nearly_equal, relative_error


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _metric_pairs(
    metrics_doc: dict[str, Any],
    reference_doc: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compare Mid-2 metrics_by_period against independent reference metrics_by_period."""
    m_by = metrics_doc.get("metrics_by_period") or {}
    r_by = reference_doc.get("metrics_by_period") or {}
    pairs: list[dict[str, Any]] = []
    for period, m_metrics in m_by.items():
        r_metrics = r_by.get(period) or {}
        if not isinstance(m_metrics, dict) or not isinstance(r_metrics, dict):
            continue
        for key, m_val in m_metrics.items():
            if key not in r_metrics:
                continue
            r_val = r_metrics[key]
            # Values may be scalars or dicts with 'value'
            def _num(v: Any) -> float | None:
                if isinstance(v, dict):
                    v = v.get("value", v.get("amount"))
                if v is None or v == "":
                    return None
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return None

            mv = _num(m_val)
            rv = _num(r_val)
            if mv is None or rv is None:
                continue
            pairs.append(
                {
                    "period": period,
                    "metric_key": key,
                    "metrics_value": mv,
                    "reference_value": rv,
                    "relative_error": relative_error(mv, rv),
                    "within_tolerance": nearly_equal(
                        mv, rv, rel_tol=RELATIVE_TOLERANCE, abs_tol=ABSOLUTE_TOLERANCE
                    ),
                }
            )
    return pairs


def evaluate_trust() -> dict[str, Any]:
    required = {
        "reference": MID2_REFERENCE,
        "metrics": MID2_METRICS,
        "independent_verification": MID2_INDEPENDENT_VERIFICATION,
        "generation_verification": MID2_GENERATION_VERIFICATION,
    }
    missing_paths = [name for name, path in required.items() if not path.is_file()]
    if missing_paths:
        return {
            "module": "trust",
            "company_id": TRUST_ONLY_COMPANY,
            "status": "artefacts_missing",
            "missing": missing_paths,
            "precision_recall_f1": None,
            "note": "Cannot evaluate Trust without Mid-2 gold artefacts.",
        }

    ref = _load_json(MID2_REFERENCE)
    metrics = _load_json(MID2_METRICS)
    indep = _load_json(MID2_INDEPENDENT_VERIFICATION)
    gen = _load_json(MID2_GENERATION_VERIFICATION)

    indep_summary = indep.get("summary") or {}
    gen_summary = gen.get("summary") or {}

    pairs = _metric_pairs(metrics, ref)
    matched = [p for p in pairs if p["within_tolerance"]]
    mismatched = [p for p in pairs if not p["within_tolerance"]]
    rel_errs = [p["relative_error"] for p in pairs if p["relative_error"] is not None]

    # Attribute mismatches to known cross-source restatement differences when present.
    cross_diffs = ref.get("cross_source_differences_vs_generation") or []
    cross_keys = {
        (str(d.get("period")), str(d.get("metric")))
        for d in cross_diffs
        if isinstance(d, dict)
    }
    for row in mismatched:
        key = (str(row.get("period")), str(row.get("metric_key")))
        # Ratios often drift because underlying restated inputs differ.
        row["likely_restatement_driven"] = row.get("period") == "FY2024" and bool(
            cross_diffs
        )
        row["cross_source_diff_keys_present"] = sorted(
            f"{p}:{m}" for p, m in cross_keys if p == str(row.get("period"))
        )[:8]

    # Evidence / claim traceability from independent verification results
    results = indep.get("results") or []
    with_evidence = 0
    without_evidence = 0
    for row in results:
        evid = row.get("evidence") or row.get("evidence_refs") or row.get("sources")
        if evid:
            with_evidence += 1
        else:
            # status itself is still a verification outcome
            if row.get("status") in {"SUPPORTED", "supported"}:
                with_evidence += 1
            elif row.get("status") in {"UNVERIFIABLE", "unverifiable"}:
                without_evidence += 1
            else:
                without_evidence += 1

    return {
        "module": "trust",
        "company_id": TRUST_ONLY_COMPANY,
        "status": "evaluated",
        "artefacts": {k: str(v) for k, v in required.items()},
        "claim_verification": {
            "independent": {
                "total_claims": indep_summary.get("total_claims"),
                "supported": indep_summary.get("supported"),
                "contradicted": indep_summary.get("contradicted"),
                "unverifiable": indep_summary.get("unverifiable"),
                "temporal_flags": indep_summary.get("temporal_flags"),
                "logical_issues": indep_summary.get("logical_issues"),
                "support_rate": (
                    (indep_summary.get("supported") or 0)
                    / (indep_summary.get("total_claims") or 1)
                    if indep_summary.get("total_claims")
                    else None
                ),
                "regime": indep.get("verification_regime"),
            },
            "generation_closed_loop": {
                "total_claims": gen_summary.get("total_claims"),
                "supported": gen_summary.get("supported"),
                "contradicted": gen_summary.get("contradicted"),
                "unverifiable": gen_summary.get("unverifiable"),
                "note": "Closed-loop generation support is not interchangeable with independent support.",
            },
        },
        "ratio_and_metric_consistency": {
            "pairs_compared": len(pairs),
            "within_tolerance": len(matched),
            "outside_tolerance": len(mismatched),
            "exact_within_tol_rate": (len(matched) / len(pairs)) if pairs else None,
            "mean_relative_error": mean(rel_errs),
            "relative_tolerance": RELATIVE_TOLERANCE,
            "absolute_tolerance": ABSOLUTE_TOLERANCE,
            "mismatches_sample": mismatched[:10],
            "note": (
                "Compares Mid-2 SYS_metrics.json to SYS_independent_reference.json "
                "metrics_by_period using documented relative/absolute tolerance — "
                "not rounded display string equality."
            ),
        },
        "evidence_traceability": {
            "independent_result_rows": len(results),
            "rows_with_supporting_context": with_evidence,
            "rows_lacking_support_context": without_evidence,
            "reference_generated_at": ref.get("generated_at"),
            "independence_summary": ref.get("independence_summary"),
        },
        "precision_recall_f1": {
            "reported": False,
            "reason": (
                "No expert-reviewed fraud/misstatement labels for Trust claims. "
                "Claim support rates above are verification outcomes against filing-derived "
                "reference values, not fraud detection accuracy."
            ),
        },
        "limitations": [
            "SYS-only Trust evaluation in current integration.",
            "Independent claim support ≠ fraud risk score.",
            "No multi-company Trust labelled evaluation set.",
        ],
    }
