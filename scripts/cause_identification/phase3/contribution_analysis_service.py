"""Phase 3 contribution analysis — consumes frozen Phase 1/2 outputs."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from .accounting_identity_registry import (
    ASSOCIATIVE_TARGET_NOTES,
    IDENTITIES,
    identities_for_target,
    registry_payload,
)
from .contribution_calculator import LevelPoint, calculate_identity_contribution
from .freeze_verification import verify_prior_phases
from .paths import PHASE1_CHANGES_JSON, PHASE2_ANOMALY_JSON


def load_phase1_changes(path: Path | None = None) -> list[dict[str, Any]]:
    payload = json.loads(Path(path or PHASE1_CHANGES_JSON).read_text(encoding="utf-8"))
    return list(payload["changes"])


def load_phase2_priority(path: Path | None = None) -> list[dict[str, Any]]:
    payload = json.loads(Path(path or PHASE2_ANOMALY_JSON).read_text(encoding="utf-8"))
    records = payload["records"]
    return [r for r in records if r.get("classification") in {"ANOMALOUS", "WATCH"}]


def build_level_index(changes: list[dict[str, Any]]) -> dict[tuple, LevelPoint]:
    """Map (company, basis, metric, year) → LevelPoint from Phase 1 change endpoints."""
    idx: dict[tuple, LevelPoint] = {}
    for rec in changes:
        cid = rec["company_id"]
        basis = rec["reporting_basis"]
        metric = rec["canonical_metric"]
        # current year
        key_c = (cid, basis, metric, int(rec["financial_year"]))
        idx[key_c] = LevelPoint(
            metric=metric,
            year=int(rec["financial_year"]),
            value=float(rec["current_value"]),
            observation_id=rec.get("current_observation_id"),
            unit=rec.get("unit"),
            currency=rec.get("currency"),
            reporting_basis=basis,
        )
        key_p = (cid, basis, metric, int(rec["previous_financial_year"]))
        idx[key_p] = LevelPoint(
            metric=metric,
            year=int(rec["previous_financial_year"]),
            value=float(rec["previous_value"]),
            observation_id=rec.get("previous_observation_id"),
            unit=rec.get("unit"),
            currency=rec.get("currency"),
            reporting_basis=basis,
        )
    return idx


def _levels_for(
    index: dict[tuple, LevelPoint],
    *,
    company_id: str,
    basis: str,
    year: int,
    metrics: tuple[str, ...],
) -> dict[str, LevelPoint]:
    out: dict[str, LevelPoint] = {}
    for m in metrics:
        pt = index.get((company_id, basis, m, year))
        if pt is not None:
            out[m] = pt
    return out


def _anomaly_ref(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "company_id": rec.get("company_id"),
        "financial_year": rec.get("financial_year"),
        "previous_financial_year": rec.get("previous_financial_year"),
        "canonical_metric": rec.get("canonical_metric"),
        "classification": rec.get("classification"),
        "anomaly_score": rec.get("anomaly_score"),
        "detection_method": rec.get("detection_method"),
        "phase1_source": rec.get("phase1_source"),
    }


def analyze_priority_record(
    anomaly: dict[str, Any],
    *,
    level_index: dict[tuple, LevelPoint],
) -> dict[str, Any]:
    cid = anomaly["company_id"]
    basis = anomaly["reporting_basis"]
    year = int(anomaly["financial_year"])
    prev_year = int(anomaly["previous_financial_year"])
    metric = anomaly["canonical_metric"]

    identities = identities_for_target(metric)
    identity_results: list[dict[str, Any]] = []
    component_rows: list[dict[str, Any]] = []

    if not identities:
        # Associative or unsupported target
        note = ASSOCIATIVE_TARGET_NOTES.get(metric)
        if note:
            classification = "ASSOCIATIVE_ONLY"
            reason = note
        else:
            classification = "NOT_SUPPORTED"
            reason = f"No accounting identity registered for target metric {metric}."
        return {
            "company_id": cid,
            "ticker": anomaly.get("ticker"),
            "financial_year": year,
            "previous_financial_year": prev_year,
            "reporting_basis": basis,
            "target_metric": metric,
            "phase2_classification": anomaly.get("classification"),
            "contribution_classification": classification,
            "identity_results": [],
            "component_contributions": [],
            "reasons": [reason],
            "phase2_anomaly": _anomaly_ref(anomaly),
            "currency": anomaly.get("currency"),
            "unit": anomaly.get("unit"),
        }

    overall_class: str | None = None
    reasons: list[str] = []
    order = {
        "DIRECT_MATHEMATICAL": 5,
        "PARTIAL_MATHEMATICAL": 4,
        "ASSOCIATIVE_ONLY": 3,
        "INSUFFICIENT_DATA": 2,
        "NOT_SUPPORTED": 1,
    }
    for ident in identities:
        prev_levels = _levels_for(
            level_index, company_id=cid, basis=basis, year=prev_year, metrics=ident.required_metrics
        )
        cur_levels = _levels_for(
            level_index, company_id=cid, basis=basis, year=year, metrics=ident.required_metrics
        )
        calc = calculate_identity_contribution(
            ident, previous_levels=prev_levels, current_levels=cur_levels
        )
        identity_results.append(calc.to_dict())
        reasons.extend(calc.reasons)

        for comp in calc.components:
            component_rows.append(
                {
                    "company_id": cid,
                    "ticker": anomaly.get("ticker"),
                    "financial_year": year,
                    "previous_financial_year": prev_year,
                    "reporting_basis": basis,
                    "target_metric": metric,
                    "component_metric": comp.component_metric,
                    "previous_component_value": comp.previous_value,
                    "current_component_value": comp.current_value,
                    "component_absolute_change": comp.absolute_change,
                    "signed_contribution": comp.signed_contribution,
                    "contribution_percentage": comp.contribution_percentage,
                    "contribution_direction": comp.contribution_direction,
                    "contribution_classification": calc.contribution_classification,
                    "accounting_identity_id": ident.identity_id,
                    "reconciliation_residual": calc.reconciliation_residual,
                    "reconciliation_status": calc.reconciliation_status,
                    "currency": anomaly.get("currency"),
                    "unit": anomaly.get("unit"),
                    "phase2_classification": anomaly.get("classification"),
                    "phase2_anomaly": _anomaly_ref(anomaly),
                    "phase1_target_refs": {
                        "previous": prev_levels.get(metric).observation_id if metric in prev_levels else None,
                        "current": cur_levels.get(metric).observation_id if metric in cur_levels else None,
                    },
                    "phase1_component_refs": {
                        "previous": prev_levels.get(comp.component_metric).observation_id
                        if comp.component_metric in prev_levels
                        else None,
                        "current": cur_levels.get(comp.component_metric).observation_id
                        if comp.component_metric in cur_levels
                        else None,
                    },
                }
            )

        # Prefer strongest classification for rollup (None starts empty).
        if overall_class is None or order.get(calc.contribution_classification, 0) > order.get(
            overall_class, 0
        ):
            overall_class = calc.contribution_classification

    if overall_class is None:
        overall_class = "NOT_SUPPORTED"

    return {
        "company_id": cid,
        "ticker": anomaly.get("ticker"),
        "financial_year": year,
        "previous_financial_year": prev_year,
        "reporting_basis": basis,
        "target_metric": metric,
        "phase2_classification": anomaly.get("classification"),
        "contribution_classification": overall_class,
        "identity_results": identity_results,
        "component_contributions": component_rows,
        "reasons": reasons,
        "phase2_anomaly": _anomaly_ref(anomaly),
        "currency": anomaly.get("currency"),
        "unit": anomaly.get("unit"),
    }


def run_contribution_analysis(
    *,
    verify_freeze: bool = True,
    phase1_changes_path: Path | None = None,
    phase2_anomaly_path: Path | None = None,
) -> dict[str, Any]:
    freeze = verify_prior_phases() if verify_freeze else {}
    changes = load_phase1_changes(phase1_changes_path)
    priority = load_phase2_priority(phase2_anomaly_path)
    level_index = build_level_index(changes)

    analyses = [analyze_priority_record(a, level_index=level_index) for a in priority]

    # Flatten component contribution rows
    component_rows: list[dict[str, Any]] = []
    for a in analyses:
        component_rows.extend(a.get("component_contributions") or [])

    class_counts: dict[str, int] = defaultdict(int)
    for a in analyses:
        class_counts[a["contribution_classification"]] += 1

    recon_counts = {"RECONCILED": 0, "NOT_RECONCILED": 0, "OTHER": 0}
    for a in analyses:
        for ir in a.get("identity_results") or []:
            st = ir.get("reconciliation_status")
            if st == "RECONCILED":
                recon_counts["RECONCILED"] += 1
            elif st == "NOT_RECONCILED":
                recon_counts["NOT_RECONCILED"] += 1
            else:
                recon_counts["OTHER"] += 1

    return {
        "phase": "cause_identification_phase3",
        "registry": registry_payload(),
        "freeze": {
            "phase1_comparable_expected": (freeze.get("phase1_freeze") or {}).get(
                "comparable_change_records_expected"
            ),
            "phase2_counts_expected": (freeze.get("phase2_freeze") or {}).get(
                "classification_counts_expected"
            ),
        },
        "priority_phase2_records": len(priority),
        "priority_breakdown": {
            "ANOMALOUS": sum(1 for p in priority if p["classification"] == "ANOMALOUS"),
            "WATCH": sum(1 for p in priority if p["classification"] == "WATCH"),
        },
        "analyses": analyses,
        "component_contribution_rows": component_rows,
        "summary": {
            "companies_processed": len({a["company_id"] for a in analyses}),
            "phase2_priority_considered": len(priority),
            "identities_registered": len(IDENTITIES),
            "contribution_classification_counts": dict(class_counts),
            "component_rows": len(component_rows),
            "reconciliation_counts": recon_counts,
            "direct_mathematical_analyses": class_counts.get("DIRECT_MATHEMATICAL", 0),
            "partial_mathematical_analyses": class_counts.get("PARTIAL_MATHEMATICAL", 0),
            "associative_only_analyses": class_counts.get("ASSOCIATIVE_ONLY", 0),
            "unsupported_analyses": class_counts.get("NOT_SUPPORTED", 0),
            "insufficient_data_analyses": class_counts.get("INSUFFICIENT_DATA", 0),
        },
    }
