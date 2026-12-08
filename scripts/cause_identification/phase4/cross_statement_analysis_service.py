"""Cause Identification Phase 4 orchestration."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from .freeze_verification import verify_prior_phases
from .paths import (
    APPROVED_TRACKS,
    PHASE1_CHANGES_JSON,
    PHASE2_ANOMALY_JSON,
    PHASE3_ANALYSES_JSON,
)
from .relationship_analyzer import YearPairAssessment, assess_year_pair
from .relationship_classifier import classify_relationship
from .relationship_registry import RELATIONSHIPS, registry_payload


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _index_changes(changes: list[dict[str, Any]]) -> dict[tuple, dict[int, dict]]:
    idx: dict[tuple, dict[int, dict]] = defaultdict(dict)
    for rec in changes:
        key = (rec["company_id"], rec["reporting_basis"], rec["canonical_metric"])
        idx[key][int(rec["financial_year"])] = rec
    return idx


def _phase2_index(records: list[dict[str, Any]]) -> dict[tuple, dict]:
    out: dict[tuple, dict] = {}
    for r in records:
        key = (
            r["company_id"],
            r["reporting_basis"],
            r["canonical_metric"],
            int(r["financial_year"]),
        )
        out[key] = r
    return out


def _phase3_index(analyses: list[dict[str, Any]]) -> dict[tuple, dict]:
    out: dict[tuple, dict] = {}
    for a in analyses:
        key = (
            a["company_id"],
            a["reporting_basis"],
            a["target_metric"],
            int(a["financial_year"]),
        )
        out[key] = a
    return out


def _compatible(rec_a: dict[str, Any], rec_b: dict[str, Any]) -> tuple[bool, str]:
    if rec_a.get("reporting_basis") != rec_b.get("reporting_basis"):
        return False, "reporting_basis_mismatch"
    if (rec_a.get("currency") or "").upper() != (rec_b.get("currency") or "").upper():
        return False, "currency_mismatch"
    # Phase 1 unit field is analysis_value_pkr for changes
    if rec_a.get("unit") != rec_b.get("unit"):
        return False, "unit_mismatch"
    if int(rec_a["financial_year"]) != int(rec_b["financial_year"]):
        return False, "year_mismatch"
    if int(rec_a["previous_financial_year"]) != int(rec_b["previous_financial_year"]):
        return False, "previous_year_mismatch"
    return True, "ok"


def evaluate_company_relationship(
    *,
    company_id: str,
    basis: str,
    spec,
    change_index: dict,
    phase2_idx: dict,
    phase3_idx: dict,
) -> list[dict[str, Any]]:
    series_a = change_index.get((company_id, basis, spec.metric_a), {})
    series_b = change_index.get((company_id, basis, spec.metric_b), {})
    years = sorted(set(series_a) & set(series_b))
    results: list[dict[str, Any]] = []
    if not years:
        results.append(
            {
                "relationship_id": spec.relationship_id,
                "company_id": company_id,
                "ticker": company_id,
                "reporting_basis": basis,
                "target_metric": spec.metric_a,
                "related_metric": spec.metric_b,
                "target_financial_year": None,
                "related_financial_year": None,
                "classification": "INSUFFICIENT_HISTORY",
                "evidence_strength": "none",
                "interpretation": "No overlapping YoY years for this relationship on this track.",
                "historical_observation_count": 0,
                "persistence_indicator": 0,
                "relationship_method": f"directional_{spec.support_mode}",
                "phase1_references": {},
                "phase2_references": {},
                "phase3_references": {},
                "currency": "PKR",
                "unit": "analysis_value_pkr",
                "reason": "no_overlapping_years",
            }
        )
        return results

    history_assessments = []
    for y in years:
        rec_a, rec_b = series_a[y], series_b[y]
        ok, why = _compatible(rec_a, rec_b)
        if not ok:
            history_assessments.append(
                YearPairAssessment(y, None, why, why)
            )
            continue
        history_assessments.append(assess_year_pair(spec, rec_a, rec_b))

    # Emit one result per overlapping year (deterministic), prioritizing clarity
    for i, y in enumerate(years):
        rec_a, rec_b = series_a[y], series_b[y]
        ok, why = _compatible(rec_a, rec_b)
        hist = history_assessments[: i + 1]
        current = hist[-1]
        if not ok:
            outcome_class = "INSUFFICIENT_HISTORY"
            interpretation = f"Incompatible pair: {why}"
            evidence = "none"
            method = f"compatibility_gate:{why}"
            reason = why
            persist = 0
            support = 0
            n = len(hist)
            pattern = why
        else:
            p3_a = phase3_idx.get((company_id, basis, spec.metric_a, y))
            p3_b = phase3_idx.get((company_id, basis, spec.metric_b, y))
            phase3_direct = False
            # Cross-statement pairs are not complete identities; only true if Phase 3 said DIRECT
            # for a shared identity involving both (does not occur for A–F registry). Keep hook.
            if p3_a and p3_a.get("contribution_classification") == "DIRECT_MATHEMATICAL":
                # Still not a cross-statement identity between A and B
                phase3_direct = False
            outcome = classify_relationship(
                spec,
                current=current,
                history_including_current=hist,
                phase3_direct_link=phase3_direct,
            )
            outcome_class = outcome.classification
            interpretation = outcome.interpretation
            evidence = outcome.evidence_strength
            method = outcome.method
            reason = outcome.reason
            persist = outcome.persistence_indicator
            support = outcome.historical_support_count
            n = outcome.historical_observation_count
            pattern = current.pattern_label

        p2_a = phase2_idx.get((company_id, basis, spec.metric_a, y))
        p2_b = phase2_idx.get((company_id, basis, spec.metric_b, y))
        p3_a = phase3_idx.get((company_id, basis, spec.metric_a, y))
        p3_b = phase3_idx.get((company_id, basis, spec.metric_b, y))

        results.append(
            {
                "relationship_id": spec.relationship_id,
                "relationship_name": spec.name,
                "company_id": company_id,
                "ticker": company_id,
                "reporting_basis": basis,
                "target_metric": spec.metric_a,
                "related_metric": spec.metric_b,
                "target_financial_year": y,
                "related_financial_year": y,
                "previous_financial_year": rec_a.get("previous_financial_year"),
                "target_previous_value": rec_a.get("previous_value"),
                "target_current_value": rec_a.get("current_value"),
                "target_absolute_change": rec_a.get("absolute_change"),
                "target_percentage_change": rec_a.get("percentage_change"),
                "target_direction": rec_a.get("change_direction"),
                "related_previous_value": rec_b.get("previous_value"),
                "related_current_value": rec_b.get("current_value"),
                "related_absolute_change": rec_b.get("absolute_change"),
                "related_percentage_change": rec_b.get("percentage_change"),
                "related_direction": rec_b.get("change_direction"),
                "directional_relationship": pattern,
                "historical_observation_count": n,
                "historical_support_count": support,
                "persistence_indicator": persist,
                "relationship_method": method,
                "classification": outcome_class,
                "evidence_strength": evidence,
                "interpretation": interpretation,
                "reason": reason,
                "forbidden_interpretation_note": spec.forbidden_interpretation,
                "phase1_references": {
                    "target_previous_observation_id": rec_a.get("previous_observation_id"),
                    "target_current_observation_id": rec_a.get("current_observation_id"),
                    "related_previous_observation_id": rec_b.get("previous_observation_id"),
                    "related_current_observation_id": rec_b.get("current_observation_id"),
                },
                "phase2_references": {
                    "target": {
                        "classification": (p2_a or {}).get("classification"),
                        "anomaly_score": (p2_a or {}).get("anomaly_score"),
                    },
                    "related": {
                        "classification": (p2_b or {}).get("classification"),
                        "anomaly_score": (p2_b or {}).get("anomaly_score"),
                    },
                    "priority_year": bool(
                        (p2_a and p2_a.get("classification") in {"ANOMALOUS", "WATCH"})
                        or (p2_b and p2_b.get("classification") in {"ANOMALOUS", "WATCH"})
                    ),
                },
                "phase3_references": {
                    "target_contribution_classification": (p3_a or {}).get(
                        "contribution_classification"
                    ),
                    "related_contribution_classification": (p3_b or {}).get(
                        "contribution_classification"
                    ),
                },
                "currency": rec_a.get("currency"),
                "unit": rec_a.get("unit"),
            }
        )
    return results


def run_phase4_analysis(
    *,
    verify_freeze: bool = True,
    company_tracks: dict[str, str] | None = None,
    phase1_changes_path: Path | None = None,
    phase2_anomaly_path: Path | None = None,
    phase3_analyses_path: Path | None = None,
) -> dict[str, Any]:
    freeze = verify_prior_phases() if verify_freeze else {}
    tracks = company_tracks or APPROVED_TRACKS
    changes = _load_json(Path(phase1_changes_path) if phase1_changes_path else PHASE1_CHANGES_JSON)[
        "changes"
    ]
    phase2 = _load_json(Path(phase2_anomaly_path) if phase2_anomaly_path else PHASE2_ANOMALY_JSON)[
        "records"
    ]
    phase3 = _load_json(
        Path(phase3_analyses_path) if phase3_analyses_path else PHASE3_ANALYSES_JSON
    )["analyses"]
    change_index = _index_changes(changes)
    phase2_idx = _phase2_index(phase2)
    phase3_idx = _phase3_index(phase3)

    all_results: list[dict[str, Any]] = []
    for cid, basis in tracks.items():
        for spec in RELATIONSHIPS:
            all_results.extend(
                evaluate_company_relationship(
                    company_id=cid,
                    basis=basis,
                    spec=spec,
                    change_index=change_index,
                    phase2_idx=phase2_idx,
                    phase3_idx=phase3_idx,
                )
            )

    counts: dict[str, int] = defaultdict(int)
    for r in all_results:
        counts[r["classification"]] += 1

    priority = [r for r in all_results if (r.get("phase2_references") or {}).get("priority_year")]
    evaluated = [r for r in all_results if r.get("target_financial_year") is not None]

    return {
        "phase": "cause_identification_phase4",
        "registry": registry_payload(),
        "freeze": {
            "phase1_ok": bool(freeze.get("phase1_freeze")),
            "phase2_ok": bool(freeze.get("phase2_freeze")),
            "phase3_ok": bool(freeze.get("phase3_freeze")),
        },
        "relationships": all_results,
        "summary": {
            "companies_evaluated": len(tracks),
            "company_tracks": dict(tracks),
            "candidate_relationships_registered": len(RELATIONSHIPS),
            "relationship_year_evaluations": len(all_results),
            "evaluations_with_overlapping_years": len(evaluated),
            "priority_phase2_linked_evaluations": len(priority),
            "classification_counts": dict(counts),
            "direct_mathematical": counts.get("DIRECT_MATHEMATICAL", 0),
            "strong_association": counts.get("STRONG_ASSOCIATION", 0),
            "moderate_association": counts.get("MODERATE_ASSOCIATION", 0),
            "temporal_association": counts.get("TEMPORAL_ASSOCIATION", 0),
            "possible_explanation": counts.get("POSSIBLE_EXPLANATION", 0),
            "unsupported": counts.get("UNSUPPORTED", 0),
            "insufficient_history": counts.get("INSUFFICIENT_HISTORY", 0),
        },
    }
