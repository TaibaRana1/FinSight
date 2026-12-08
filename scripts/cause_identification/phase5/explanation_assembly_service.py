"""Assemble evidence-grounded explanations from frozen Phase 1–4 outputs."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from .claim_generator import generate_claims, narrative_from_claims
from .contradiction_detector import detect_conflicts
from .explanation_classifier import (
    CLASS_ASSOC,
    CLASS_INSUFFICIENT,
    CLASS_MATH,
    CLASS_PARTIAL,
    CLASS_POSSIBLE,
    CLASS_UNRESOLVED,
    SUPPORTIVE_P4,
    classify_explanation,
)
from .freeze_verification import verify_prior_phases
from .ids import (
    anomaly_id as make_anomaly_id,
    change_id as make_change_id,
    explanation_id as make_explanation_id,
    phase3_analysis_id,
    phase3_component_id,
    phase4_result_id,
    record_key,
)
from .paths import (
    APPROVED_TRACKS,
    PHASE1_CHANGES_JSON,
    PHASE2_ANOMALY_JSON,
    PHASE3_ANALYSES_JSON,
    PHASE3_DERIVED,
    PHASE4_RELATIONSHIPS_JSON,
)


PRIORITY = frozenset({"ANOMALOUS", "WATCH"})
EXCLUDED = frozenset({"NORMAL", "INSUFFICIENT_HISTORY"})


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_anomaly(row: dict[str, Any]) -> dict[str, Any]:
    metric = row.get("canonical_metric") or row.get("metric")
    out = dict(row)
    out["metric"] = metric
    return out


def _index_changes(changes: list[dict[str, Any]]) -> dict[tuple, dict[str, Any]]:
    idx: dict[tuple, dict[str, Any]] = {}
    for c in changes:
        metric = c.get("canonical_metric") or c.get("metric_name")
        key = record_key(c["company_id"], c["reporting_basis"], c["financial_year"], metric)
        idx[key] = c
    return idx


def _index_phase3(analyses: list[dict[str, Any]]) -> dict[tuple, dict[str, Any]]:
    idx: dict[tuple, dict[str, Any]] = {}
    for a in analyses:
        key = record_key(
            a["company_id"], a["reporting_basis"], a["financial_year"], a["target_metric"]
        )
        idx[key] = a
    return idx


def _relationships_for_anomaly(
    anomaly: dict[str, Any], relationships: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Link Phase 4 rows that share company/basis/year and involve the anomaly metric."""
    cid = anomaly["company_id"]
    basis = anomaly["reporting_basis"]
    fy = int(anomaly["financial_year"])
    metric = anomaly["metric"]
    hits: list[dict[str, Any]] = []
    for r in relationships:
        if r.get("company_id") != cid:
            continue
        if r.get("reporting_basis") != basis:
            continue
        if int(r.get("target_financial_year") or -1) != fy:
            continue
        if r.get("target_metric") == metric or r.get("related_metric") == metric:
            hits.append(r)
    # Stable order
    hits.sort(
        key=lambda x: (
            x.get("relationship_id") or "",
            x.get("target_metric") or "",
            x.get("related_metric") or "",
        )
    )
    return hits


def _pct_valid(change: dict[str, Any] | None, anomaly: dict[str, Any]) -> bool:
    calc = None
    if change is not None:
        calc = change.get("calculation_status")
    if calc is None:
        calc = (anomaly.get("phase1_source") or {}).get("calculation_status")
    if calc in {"OK_NEGATIVE_PRIOR", "INVALID_PERCENTAGE", "NEGATIVE_PRIOR"}:
        return False
    prev = anomaly.get("previous_value")
    try:
        if prev is not None and float(prev) == 0:
            return False
    except (TypeError, ValueError):
        return False
    return True


def assemble_one(
    anomaly: dict[str, Any],
    *,
    changes_idx: dict[tuple, dict[str, Any]],
    phase3_idx: dict[tuple, dict[str, Any]],
    relationships: list[dict[str, Any]],
) -> dict[str, Any]:
    a = _normalize_anomaly(anomaly)
    ticker = a["ticker"]
    basis = a["reporting_basis"]
    fy = int(a["financial_year"])
    metric = a["metric"]
    key = record_key(a["company_id"], basis, fy, metric)

    aid = make_anomaly_id(
        ticker=ticker, reporting_basis=basis, financial_year=fy, metric=metric
    )
    eid = make_explanation_id(
        ticker=ticker, reporting_basis=basis, financial_year=fy, metric=metric
    )
    chg = changes_idx.get(key)
    cid = (
        make_change_id(
            ticker=ticker, reporting_basis=basis, financial_year=fy, metric=metric
        )
        if chg
        else None
    )

    p3 = phase3_idx.get(key)
    p3_id = (
        phase3_analysis_id(
            ticker=ticker, reporting_basis=basis, financial_year=fy, metric=metric
        )
        if p3
        else None
    )
    p3_class = (p3 or {}).get("contribution_classification")

    contributions: list[dict[str, Any]] = []
    if p3:
        for c in p3.get("component_contributions") or []:
            row = dict(c)
            row["contribution_id"] = phase3_component_id(
                ticker=ticker,
                reporting_basis=basis,
                financial_year=fy,
                target_metric=metric,
                component_metric=c["component_metric"],
            )
            contributions.append(row)

    rels = _relationships_for_anomaly(a, relationships)
    rel_ids = [
        phase4_result_id(
            relationship_id=r["relationship_id"],
            ticker=ticker,
            reporting_basis=basis,
            financial_year=int(r["target_financial_year"]),
        )
        for r in rels
    ]

    supportive = [r for r in rels if r.get("classification") in SUPPORTIVE_P4]
    unsupported = [r for r in rels if r.get("classification") == "UNSUPPORTED"]

    conflicts = detect_conflicts(
        anomaly=a, relationships=rels, phase3_class=p3_class
    )
    has_conflict = bool(conflicts)

    class_result = classify_explanation(
        phase3_class=p3_class,
        supportive_relationships=supportive,
        unsupported_relationships=unsupported,
        has_conflict=has_conflict
        and any(
            c.get("conflict_type") == "supportive_vs_unsupported_relationships"
            for c in conflicts
        ),
    )

    limitations: list[str] = []
    unresolved: list[str] = []
    if p3_class == "PARTIAL_MATHEMATICAL":
        limitations.append(
            "Partial mathematical bridge is incomplete; residual is not explained."
        )
    if p3_class in {None, "ASSOCIATIVE_ONLY", "NOT_SUPPORTED"}:
        unresolved.append(
            "No complete accounting identity attributes the anomaly to components."
        )
    if p3_class == "INSUFFICIENT_DATA":
        unresolved.append("Required component observations are missing.")
        limitations.append("Missing observations were not imputed as zero.")
    if supportive:
        limitations.append(
            "Cross-statement associations are contextual, not causal proof."
        )
    if has_conflict:
        limitations.append("Contradictory relationship evidence is retained explicitly.")
    if not _pct_valid(chg, a):
        limitations.append(
            "Percentage change withheld due to negative-prior / invalid-percentage safeguard."
        )
    limitations.append(
        "Engine does not assert payment delays, collection failure, fraud, or liquidity distress."
    )

    claims = generate_claims(
        explanation_id=eid,
        anomaly=a,
        anomaly_id=aid,
        change=chg,
        change_id=cid,
        phase3=p3,
        phase3_id=p3_id,
        contributions=contributions,
        relationships=rels,
        relationship_ids=rel_ids,
        classification=class_result.classification,
        conflicts=conflicts,
    )

    narrative = narrative_from_claims(
        classification=class_result.classification,
        evidence_strength=class_result.evidence_strength,
        claims=claims,
        limitations=limitations,
        unresolved=unresolved,
    )

    stage_b_refs = []
    if chg:
        if chg.get("previous_observation_id"):
            stage_b_refs.append(chg["previous_observation_id"])
        if chg.get("current_observation_id"):
            stage_b_refs.append(chg["current_observation_id"])
    else:
        src = a.get("phase1_source") or {}
        if src.get("previous_observation_id"):
            stage_b_refs.append(src["previous_observation_id"])
        if src.get("current_observation_id"):
            stage_b_refs.append(src["current_observation_id"])

    evidence_rows = [
        {
            "explanation_id": eid,
            "evidence_id": aid,
            "evidence_source": "phase2",
            "evidence_type": "anomaly_record",
            "company_id": a["company_id"],
            "financial_year": fy,
            "reporting_basis": basis,
            "metric": metric,
            "classification": a["classification"],
            "notes": a.get("detection_reason") or "",
        }
    ]
    if cid and chg:
        evidence_rows.append(
            {
                "explanation_id": eid,
                "evidence_id": cid,
                "evidence_source": "phase1",
                "evidence_type": "change_record",
                "company_id": a["company_id"],
                "financial_year": fy,
                "reporting_basis": basis,
                "metric": metric,
                "classification": chg.get("calculation_status"),
                "notes": chg.get("notes") or "",
            }
        )
    for oid in stage_b_refs:
        evidence_rows.append(
            {
                "explanation_id": eid,
                "evidence_id": oid,
                "evidence_source": "stage_b",
                "evidence_type": "observation",
                "company_id": a["company_id"],
                "financial_year": fy,
                "reporting_basis": basis,
                "metric": metric,
                "classification": "observation",
                "notes": "",
            }
        )
    if p3_id and p3:
        evidence_rows.append(
            {
                "explanation_id": eid,
                "evidence_id": p3_id,
                "evidence_source": "phase3",
                "evidence_type": "contribution_analysis",
                "company_id": a["company_id"],
                "financial_year": fy,
                "reporting_basis": basis,
                "metric": metric,
                "classification": p3_class,
                "notes": "; ".join(p3.get("reasons") or []),
            }
        )
    for c in contributions:
        evidence_rows.append(
            {
                "explanation_id": eid,
                "evidence_id": c["contribution_id"],
                "evidence_source": "phase3",
                "evidence_type": "component_contribution",
                "company_id": a["company_id"],
                "financial_year": fy,
                "reporting_basis": basis,
                "metric": c.get("component_metric"),
                "classification": c.get("contribution_classification"),
                "notes": f"signed_contribution={c.get('signed_contribution')}",
            }
        )
    for r, rid in zip(rels, rel_ids):
        evidence_rows.append(
            {
                "explanation_id": eid,
                "evidence_id": rid,
                "evidence_source": "phase4",
                "evidence_type": "relationship_result",
                "company_id": a["company_id"],
                "financial_year": fy,
                "reporting_basis": basis,
                "metric": f"{r.get('target_metric')}↔{r.get('related_metric')}",
                "classification": r.get("classification"),
                "notes": r.get("reason") or "",
            }
        )

    contrib_out = []
    for c in contributions:
        contrib_out.append(
            {
                "explanation_id": eid,
                "contribution_id": c["contribution_id"],
                "phase3_analysis_id": p3_id,
                "target_metric": metric,
                "component_metric": c.get("component_metric"),
                "signed_contribution": c.get("signed_contribution"),
                "contribution_percentage": c.get("contribution_percentage"),
                "contribution_direction": c.get("contribution_direction"),
                "contribution_classification": c.get("contribution_classification"),
                "accounting_identity_id": c.get("accounting_identity_id"),
                "reconciliation_status": c.get("reconciliation_status"),
                "reconciliation_residual": c.get("reconciliation_residual"),
                "limitation": (
                    "PARTIAL — not a complete bridge"
                    if p3_class == "PARTIAL_MATHEMATICAL"
                    else "Identity-local contribution only"
                ),
            }
        )

    rel_out = []
    for r, rid in zip(rels, rel_ids):
        rel_out.append(
            {
                "explanation_id": eid,
                "relationship_result_id": rid,
                "relationship_id": r.get("relationship_id"),
                "relationship_name": r.get("relationship_name"),
                "target_metric": r.get("target_metric"),
                "related_metric": r.get("related_metric"),
                "classification": r.get("classification"),
                "evidence_strength": r.get("evidence_strength"),
                "directional_relationship": r.get("directional_relationship"),
                "interpretation": r.get("interpretation"),
                "causation_asserted": False,
                "forbidden_note_preserved": r.get("forbidden_interpretation_note"),
            }
        )

    pct = a.get("percentage_change")
    pct_out = pct if _pct_valid(chg, a) else None

    explanation = {
        "explanation_id": eid,
        "anomaly_id": aid,
        "change_id": cid,
        "company_id": a["company_id"],
        "ticker": ticker,
        "reporting_basis": basis,
        "financial_year": fy,
        "previous_financial_year": a.get("previous_financial_year"),
        "target_metric": metric,
        "anomaly_classification": a["classification"],
        "anomaly_score": a.get("anomaly_score"),
        "change_direction": a.get("change_direction"),
        "previous_value": a.get("previous_value"),
        "current_value": a.get("current_value"),
        "absolute_change": a.get("absolute_change"),
        "percentage_change": pct_out,
        "percentage_change_valid": _pct_valid(chg, a),
        "phase3_classification": p3_class,
        "phase3_analysis_id": p3_id,
        "explanation_classification": class_result.classification,
        "evidence_strength": class_result.evidence_strength,
        "classification_reason": class_result.reason,
        "narrative": narrative,
        "limitations": " | ".join(limitations),
        "unresolved_questions": " | ".join(unresolved)
        if unresolved
        else "None recorded beyond classification limits.",
        "supportive_relationship_count": len(supportive),
        "unsupported_relationship_count": len(unsupported),
        "contribution_component_count": len(contributions),
        "claim_count": len(claims),
        "conflict_count": len(conflicts),
        "stage_b_observation_ids": ",".join(stage_b_refs),
        "currency": a.get("currency") or "PKR",
        "unit": a.get("unit") or "analysis_value_pkr",
    }

    return {
        "explanation": explanation,
        "claims": claims,
        "evidence": evidence_rows,
        "contributions": contrib_out,
        "relationships": rel_out,
        "conflicts": conflicts,
    }


def run_phase5_assembly(
    *,
    verify_freeze: bool = True,
    company_tracks: dict[str, str] | None = None,
    phase1_changes_path: Path | None = None,
    phase2_anomaly_path: Path | None = None,
    phase3_analyses_path: Path | None = None,
    phase4_relationships_path: Path | None = None,
    expected_priority_count: int | None = None,
) -> dict[str, Any]:
    freeze_info = verify_prior_phases() if verify_freeze else {}
    tracks = company_tracks or APPROVED_TRACKS
    # Tier A freeze used expected_priority_count=72; Wave 2 cohorts pass an explicit count.
    priority_expected = (
        expected_priority_count
        if expected_priority_count is not None
        else (None if company_tracks is not None else 72)
    )

    anomalies_doc = _load_json(Path(phase2_anomaly_path) if phase2_anomaly_path else PHASE2_ANOMALY_JSON)
    changes_doc = _load_json(Path(phase1_changes_path) if phase1_changes_path else PHASE1_CHANGES_JSON)
    phase3_doc = _load_json(
        Path(phase3_analyses_path) if phase3_analyses_path else PHASE3_ANALYSES_JSON
    )
    phase4_doc = _load_json(
        Path(phase4_relationships_path) if phase4_relationships_path else PHASE4_RELATIONSHIPS_JSON
    )
    # Optional component file path retained for schema awareness
    _ = PHASE3_DERIVED / "component_contributions.json"

    all_anomalies = [_normalize_anomaly(r) for r in anomalies_doc["records"]]
    changes_idx = _index_changes(changes_doc["changes"])
    phase3_idx = _index_phase3(phase3_doc["analyses"])
    relationships = phase4_doc["relationships"]

    exclusions: list[dict[str, Any]] = []
    priority: list[dict[str, Any]] = []

    for a in all_anomalies:
        ticker = a["ticker"]
        basis = a["reporting_basis"]
        expected_basis = tracks.get(ticker)
        if expected_basis is None:
            exclusions.append(
                {
                    "anomaly_id": make_anomaly_id(
                        ticker=ticker,
                        reporting_basis=basis,
                        financial_year=int(a["financial_year"]),
                        metric=a["metric"],
                    ),
                    "company_id": a["company_id"],
                    "ticker": ticker,
                    "financial_year": a["financial_year"],
                    "metric": a["metric"],
                    "classification": a["classification"],
                    "exclusion_reason": "ticker_not_in_approved_tier_a_tracks",
                }
            )
            continue
        if basis != expected_basis:
            exclusions.append(
                {
                    "anomaly_id": make_anomaly_id(
                        ticker=ticker,
                        reporting_basis=basis,
                        financial_year=int(a["financial_year"]),
                        metric=a["metric"],
                    ),
                    "company_id": a["company_id"],
                    "ticker": ticker,
                    "financial_year": a["financial_year"],
                    "metric": a["metric"],
                    "classification": a["classification"],
                    "exclusion_reason": (
                        f"reporting_basis_mismatch expected={expected_basis} actual={basis}"
                    ),
                }
            )
            continue
        if a["classification"] in EXCLUDED:
            exclusions.append(
                {
                    "anomaly_id": make_anomaly_id(
                        ticker=ticker,
                        reporting_basis=basis,
                        financial_year=int(a["financial_year"]),
                        metric=a["metric"],
                    ),
                    "company_id": a["company_id"],
                    "ticker": ticker,
                    "financial_year": a["financial_year"],
                    "metric": a["metric"],
                    "classification": a["classification"],
                    "exclusion_reason": (
                        "not_priority_anomaly_NORMAL_or_INSUFFICIENT_HISTORY"
                    ),
                }
            )
            continue
        if a["classification"] not in PRIORITY:
            exclusions.append(
                {
                    "anomaly_id": make_anomaly_id(
                        ticker=ticker,
                        reporting_basis=basis,
                        financial_year=int(a["financial_year"]),
                        metric=a["metric"],
                    ),
                    "company_id": a["company_id"],
                    "ticker": ticker,
                    "financial_year": a["financial_year"],
                    "metric": a["metric"],
                    "classification": a["classification"],
                    "exclusion_reason": f"unexpected_classification_{a['classification']}",
                }
            )
            continue
        priority.append(a)

    # Deterministic order
    priority.sort(
        key=lambda x: (
            x["ticker"],
            x["reporting_basis"],
            int(x["financial_year"]),
            x["metric"],
        )
    )

    assembled = [
        assemble_one(
            a,
            changes_idx=changes_idx,
            phase3_idx=phase3_idx,
            relationships=relationships,
        )
        for a in priority
    ]

    explanations = [x["explanation"] for x in assembled]
    claims = [c for x in assembled for c in x["claims"]]
    evidence = [e for x in assembled for e in x["evidence"]]
    contributions = [c for x in assembled for c in x["contributions"]]
    rel_rows = [r for x in assembled for r in x["relationships"]]
    conflicts = [c for x in assembled for c in x["conflicts"]]

    class_counts = Counter(e["explanation_classification"] for e in explanations)
    anomaly_counts = Counter(e["anomaly_classification"] for e in explanations)

    claims_with_refs = sum(
        1
        for c in claims
        if c.get("supporting_evidence_ids")
        or c.get("claim_classification") == "MISSING_EVIDENCE"
    )

    validation = _run_validation_checks(
        explanations=explanations,
        claims=claims,
        evidence=evidence,
        contributions=contributions,
        priority=priority,
        all_anomalies=all_anomalies,
        approved_tracks=tracks,
        expected_priority_count=priority_expected,
    )

    summary = {
        "phase": "cause_identification_phase5",
        "companies_processed": sorted(tracks.keys()),
        "companies_count": len(tracks),
        "company_tracks": dict(tracks),
        "anomalous_considered": anomaly_counts.get("ANOMALOUS", 0),
        "watch_considered": anomaly_counts.get("WATCH", 0),
        "explanations_assembled": len(explanations),
        "classification_counts": {
            CLASS_MATH: class_counts.get(CLASS_MATH, 0),
            CLASS_PARTIAL: class_counts.get(CLASS_PARTIAL, 0),
            CLASS_ASSOC: class_counts.get(CLASS_ASSOC, 0),
            CLASS_POSSIBLE: class_counts.get(CLASS_POSSIBLE, 0),
            CLASS_UNRESOLVED: class_counts.get(CLASS_UNRESOLVED, 0),
            CLASS_INSUFFICIENT: class_counts.get(CLASS_INSUFFICIENT, 0),
        },
        "claims_generated": len(claims),
        "claims_with_evidence_references": claims_with_refs,
        "contradictory_evidence_cases": len(conflicts),
        "exclusions_count": len(exclusions),
        "evidence_rows": len(evidence),
        "contribution_rows": len(contributions),
        "relationship_rows": len(rel_rows),
        "validation_pass": all(v["status"] == "PASS" for v in validation),
        "validation_checks": len(validation),
    }

    return {
        "summary": summary,
        "explanations": explanations,
        "claims": claims,
        "evidence": evidence,
        "contributions": contributions,
        "relationships": rel_rows,
        "exclusions": exclusions,
        "conflicts": conflicts,
        "validation_checks": validation,
        "freeze": freeze_info,
    }


def _run_validation_checks(
    *,
    explanations: list[dict[str, Any]],
    claims: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    contributions: list[dict[str, Any]],
    priority: list[dict[str, Any]],
    all_anomalies: list[dict[str, Any]],
    approved_tracks: dict[str, str] | None = None,
    expected_priority_count: int | None = 72,
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    tracks = approved_tracks or APPROVED_TRACKS

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append(
            {
                "check_id": f"V{len(checks)+1:02d}",
                "check_name": name,
                "status": "PASS" if ok else "FAIL",
                "detail": detail,
            }
        )

    if expected_priority_count is None:
        add(
            "priority_count_matches_assembled",
            len(priority) == len(explanations),
            f"priority anomalies assembled from={len(priority)} (cohort-flexible)",
        )
    else:
        add(
            "priority_count_expected",
            len(priority) == int(expected_priority_count),
            f"priority anomalies assembled from={len(priority)} expected={expected_priority_count}",
        )
    add(
        "one_explanation_per_priority",
        len(explanations) == len(priority),
        f"explanations={len(explanations)} priority={len(priority)}",
    )
    exp_ids = [e["explanation_id"] for e in explanations]
    add(
        "stable_unique_explanation_ids",
        len(exp_ids) == len(set(exp_ids)),
        f"unique={len(set(exp_ids))} total={len(exp_ids)}",
    )

    # Phase 2 classifications unchanged for priority set
    p2_map = {
        record_key(
            a["company_id"], a["reporting_basis"], a["financial_year"], a["metric"]
        ): a["classification"]
        for a in all_anomalies
    }
    mismatch = 0
    for e in explanations:
        k = record_key(
            e["company_id"], e["reporting_basis"], e["financial_year"], e["target_metric"]
        )
        if p2_map.get(k) != e["anomaly_classification"]:
            mismatch += 1
    add(
        "phase2_classifications_unchanged",
        mismatch == 0,
        f"mismatches={mismatch}",
    )

    # Claims evidence refs
    evidence_ids = {e["evidence_id"] for e in evidence}
    evidence_ids.update(e["explanation_id"] for e in explanations)
    missing_ref = 0
    for c in claims:
        if c["claim_classification"] == "MISSING_EVIDENCE":
            continue
        refs = [x for x in (c.get("supporting_evidence_ids") or "").split(",") if x]
        if not refs:
            missing_ref += 1
            continue
        for r in refs:
            if r not in evidence_ids and not r.startswith("EXP::"):
                # conflict ids / analysis ids should be in evidence
                if r.startswith("CONF::"):
                    continue
                if r not in evidence_ids:
                    missing_ref += 1
                    break
    add(
        "claims_have_evidence_refs",
        missing_ref == 0,
        f"missing_or_invalid_ref_claims={missing_ref}",
    )

    # Partial never labeled complete math
    bad_partial = [
        e
        for e in explanations
        if e.get("phase3_classification") == "PARTIAL_MATHEMATICAL"
        and e["explanation_classification"] == CLASS_MATH
    ]
    add(
        "partial_not_promoted_to_math",
        len(bad_partial) == 0,
        f"bad={len(bad_partial)}",
    )

    # Association never becomes MATHEMATICALLY_SUPPORTED without DIRECT
    bad_assoc = [
        e
        for e in explanations
        if e["explanation_classification"] == CLASS_MATH
        and e.get("phase3_classification") != "DIRECT_MATHEMATICAL"
    ]
    add(
        "math_requires_direct_phase3",
        len(bad_assoc) == 0,
        f"bad={len(bad_assoc)}",
    )

    # No confidence percentages invented
    has_conf_pct = any(
        "confidence_percent" in e or "confidence_pct" in e for e in explanations
    )
    add("no_confidence_percentages", not has_conf_pct, "scanned explanation fields")

    # Forbidden causal language in narratives
    forbidden = [
        "definitively caused",
        "failed to pay",
        "accounting fraud",
        "proves fraud",
        "liquidity crisis",
        "customers failed",
    ]
    hits = 0
    for e in explanations:
        text = (e.get("narrative") or "").lower()
        if any(f in text for f in forbidden):
            hits += 1
    add("no_forbidden_causal_language", hits == 0, f"hits={hits}")

    # Cross-company contamination: evidence company must match explanation
    contam = 0
    exp_company = {e["explanation_id"]: e["company_id"] for e in explanations}
    for ev in evidence:
        if exp_company.get(ev["explanation_id"]) != ev.get("company_id"):
            contam += 1
    add("no_cross_company_contamination", contam == 0, f"contam={contam}")

    # Reporting basis match approved tracks
    basis_bad = [
        e
        for e in explanations
        if tracks.get(e["ticker"]) != e["reporting_basis"]
    ]
    add(
        "reporting_basis_matches_approved_track",
        len(basis_bad) == 0,
        f"bad={len(basis_bad)}",
    )

    # Contribution classifications not silently upgraded
    upgraded = [
        c
        for c in contributions
        if c.get("contribution_classification") == "PARTIAL_MATHEMATICAL"
        and "PARTIAL" not in (c.get("limitation") or "")
    ]
    add(
        "partial_contributions_flagged",
        len(upgraded) == 0,
        f"unflagged_partial={len(upgraded)}",
    )

    # Duplicate explanation evidence pairs
    pairs = [(e["explanation_id"], e["evidence_id"], e["evidence_type"]) for e in evidence]
    add(
        "no_duplicate_evidence_rows",
        len(pairs) == len(set(pairs)),
        f"rows={len(pairs)} unique={len(set(pairs))}",
    )

    return checks
