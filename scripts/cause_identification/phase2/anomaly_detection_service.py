"""Phase 2 anomaly detection service — consumes frozen Phase 1 change records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .anomaly_classifier import (
    CLASS_INSUFFICIENT,
    CLASS_NOT_EVALUABLE,
    ClassificationResult,
    classify_from_sample,
)
from .freeze_manifest import assert_phase1_immutable
from .historical_baseline import (
    EVALUABLE_CALC_STATUSES,
    feature_value,
    group_changes_by_series,
    historical_feature_sample,
    prior_records,
)
from .metric_detection_config import PHASE2_METRICS, get_metric_config
from .paths import PHASE1_CHANGES_JSON, PHASE1_SUMMARY_JSON


def load_phase1_changes(path: Path | None = None) -> list[dict[str, Any]]:
    p = Path(path) if path else PHASE1_CHANGES_JSON
    payload = json.loads(p.read_text(encoding="utf-8"))
    changes = payload.get("changes")
    if not isinstance(changes, list):
        raise ValueError(f"Invalid Phase 1 changes payload: {p}")
    return changes


def load_phase1_summary(path: Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else PHASE1_SUMMARY_JSON
    return json.loads(p.read_text(encoding="utf-8"))


def _phase1_ref(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "previous_observation_id": rec.get("previous_observation_id"),
        "current_observation_id": rec.get("current_observation_id"),
        "calculation_status": rec.get("calculation_status"),
        "eligibility_status": rec.get("eligibility_status"),
        "comparability_status": rec.get("comparability_status"),
        "evidence_status": rec.get("evidence_status"),
        "source_reference": rec.get("source_reference"),
    }


def _not_evaluable(rec: dict[str, Any], reason: str) -> dict[str, Any]:
    return _assemble(
        rec,
        ClassificationResult(
            classification=CLASS_NOT_EVALUABLE,
            anomaly_score=None,
            detection_method="input_gate",
            detection_reason=reason,
            confidence="NONE",
            historical_baseline={},
            historical_observation_count=0,
        ),
        interpretation_note="",
    )


def _assemble(
    rec: dict[str, Any],
    result: ClassificationResult,
    *,
    interpretation_note: str,
) -> dict[str, Any]:
    return {
        "company_id": rec.get("company_id"),
        "ticker": rec.get("ticker"),
        "financial_year": rec.get("financial_year"),
        "previous_financial_year": rec.get("previous_financial_year"),
        "reporting_basis": rec.get("reporting_basis"),
        "metric": rec.get("canonical_metric"),
        "canonical_metric": rec.get("canonical_metric"),
        "current_value": rec.get("current_value"),
        "previous_value": rec.get("previous_value"),
        "absolute_change": rec.get("absolute_change"),
        "percentage_change": rec.get("percentage_change"),
        "change_direction": rec.get("change_direction"),
        "unit": rec.get("unit"),
        "currency": rec.get("currency"),
        "detection_method": result.detection_method,
        "historical_baseline": result.historical_baseline,
        "historical_observation_count": result.historical_observation_count,
        "anomaly_score": result.anomaly_score,
        "classification": result.classification,
        "detection_reason": result.detection_reason,
        "confidence": result.confidence,
        "evidence_strength": result.confidence,
        "modified_z": result.modified_z,
        "interpretation_note": interpretation_note,
        "phase1_source": _phase1_ref(rec),
    }


def evaluate_record(
    rec: dict[str, Any],
    series: list[dict[str, Any]],
) -> dict[str, Any]:
    metric = rec.get("canonical_metric")
    if metric not in PHASE2_METRICS:
        return _not_evaluable(rec, f"Metric {metric} is outside Phase 2 supported set.")

    calc = rec.get("calculation_status")
    if calc not in EVALUABLE_CALC_STATUSES:
        return _not_evaluable(
            rec, f"Phase 1 calculation_status={calc} is not evaluable for anomaly detection."
        )
    if rec.get("absolute_change") is None:
        return _not_evaluable(rec, "Missing absolute_change from Phase 1.")

    config = get_metric_config(str(metric))
    priors = prior_records(series, financial_year=int(rec["financial_year"]))

    # Choose feature: prefer pct when valid ordinary OK; else abs_change.
    primary = config.primary_feature
    observed_primary = feature_value(rec, primary)
    use_feature = primary
    observed = observed_primary
    if observed is None:
        use_feature = config.fallback_feature
        observed = feature_value(rec, use_feature)
        if observed is None:
            return _not_evaluable(
                rec,
                f"Neither {primary} nor {config.fallback_feature} available for this record.",
            )

    sample = historical_feature_sample(priors, feature=use_feature)
    # If primary was requested but history for that feature is thin while abs history exists,
    # and current also has abs, allow fallback when primary sample insufficient and primary
    # was unavailable historically for negative priors — already handled by feature_value.
    if len(sample) < config.min_prior_for_eval and use_feature == primary:
        abs_sample = historical_feature_sample(priors, feature="abs_change")
        abs_obs = feature_value(rec, "abs_change")
        if abs_obs is not None and len(abs_sample) >= config.min_prior_for_eval:
            use_feature = "abs_change"
            observed = abs_obs
            sample = abs_sample

    result = classify_from_sample(
        observed_feature=float(observed),
        sample=sample,
        config=config,
        feature_name=use_feature,
    )

    # Persistence signal (does not alone create ANOMALOUS without score support).
    persistence_note = ""
    if result.classification in {"WATCH", "ANOMALOUS"} and len(priors) >= 1:
        prev = priors[-1]
        if (
            prev.get("change_direction")
            and prev.get("change_direction") == rec.get("change_direction")
            and prev.get("change_direction") in {"INCREASE", "DECREASE"}
        ):
            persistence_note = (
                f" Direction persists vs prior year ({rec.get('change_direction')})."
            )
            result.detection_reason = result.detection_reason + persistence_note

    return _assemble(rec, result, interpretation_note=config.interpretation_note)


def detect_anomalies(
    changes: list[dict[str, Any]] | None = None,
    *,
    verify_freeze: bool = True,
) -> dict[str, Any]:
    if verify_freeze:
        freeze = assert_phase1_immutable()
    else:
        freeze = {"note": "freeze verification skipped"}

    if changes is None:
        changes = load_phase1_changes()
        summary = load_phase1_summary()
        expected = summary.get("comparable_change_records")
        if expected is not None and len(changes) != int(expected):
            raise RuntimeError(
                f"Phase 1 change count {len(changes)} != summary comparable_change_records {expected}"
            )
    else:
        summary = {"comparable_change_records": len(changes)}

    grouped = group_changes_by_series(changes)
    results: list[dict[str, Any]] = []
    for rec in changes:
        from .historical_baseline import SeriesKey

        key = SeriesKey.from_record(rec)
        series = grouped.get(key, [])
        results.append(evaluate_record(rec, series))

    counts: dict[str, int] = {}
    for r in results:
        counts[r["classification"]] = counts.get(r["classification"], 0) + 1

    return {
        "phase": "cause_identification_phase2",
        "phase1_freeze": {
            "comparable_change_records_expected": freeze.get("comparable_change_records_expected"),
            "sha256": freeze.get("sha256"),
        },
        "phase1_summary_ref": {
            "comparable_change_records": summary.get("comparable_change_records"),
            "supported_metrics": summary.get("supported_metrics"),
        },
        "records_assessed": len(results),
        "classification_counts": counts,
        "anomaly_records": results,
    }
