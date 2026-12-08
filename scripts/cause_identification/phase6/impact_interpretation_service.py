"""Assemble financial impact interpretations from frozen Phase 5 explanations."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from .freeze_verification import verify_prior_phases
from .impact_categories import (
    ADVERSE_CATEGORIES,
    CAT_INSUFFICIENT,
    CAT_NO_RULE,
    CAT_WORKING_CAPITAL,
    EVIDENCE_COMPLETE,
    EVIDENCE_INSUFFICIENT,
    EVIDENCE_PARTIAL,
    SEVERITY_NOT_ASSIGNED,
)
from .impact_rule_registry import context_metric_decreased, rules_for
from .paths import (
    APPROVED_TRACKS,
    PHASE5_CONTRIBUTIONS_CSV,
    PHASE5_EXPLANATIONS_JSON,
    PHASE5_RELATIONSHIPS_CSV,
    PHASE5_SUMMARY_JSON,
)
from .severity_classifier import assign_severity


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _fmt_pkr(v: Any) -> str:
    if v is None:
        return "n/a"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    sign = "-" if x < 0 else ""
    return f"{sign}PKR {abs(x):,.0f}"


def _evidence_completeness(
    *,
    explanation: dict[str, Any],
    contributions: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
) -> str:
    e_class = explanation.get("explanation_classification")
    if e_class == "INSUFFICIENT_EVIDENCE":
        return EVIDENCE_INSUFFICIENT
    if explanation.get("previous_value") is None or explanation.get("current_value") is None:
        return EVIDENCE_INSUFFICIENT
    supportive_rel = [
        r
        for r in relationships
        if r.get("classification")
        in {
            "STRONG_ASSOCIATION",
            "MODERATE_ASSOCIATION",
            "TEMPORAL_ASSOCIATION",
            "POSSIBLE_EXPLANATION",
            "DIRECT_MATHEMATICAL",
        }
    ]
    p3 = explanation.get("phase3_classification")
    strong_p3 = p3 in {"DIRECT_MATHEMATICAL", "PARTIAL_MATHEMATICAL"}
    if strong_p3 or contributions or supportive_rel:
        return EVIDENCE_COMPLETE
    if e_class in {"POSSIBLE_EXPLANATION", "ASSOCIATION_SUPPORTED", "UNRESOLVED"}:
        return EVIDENCE_PARTIAL
    return EVIDENCE_PARTIAL


def _observed_facts_text(explanation: dict[str, Any]) -> str:
    pct = explanation.get("percentage_change")
    if explanation.get("percentage_change_valid") and pct is not None:
        try:
            pct_txt = f"{float(pct):+.2f}%"
        except (TypeError, ValueError):
            pct_txt = "n/a"
    else:
        pct_txt = "percentage withheld (invalid/negative-prior safeguard)"
    return (
        f"Observed fact: {explanation.get('ticker')} {explanation.get('target_metric')} "
        f"{(explanation.get('change_direction') or '').lower()} from "
        f"{_fmt_pkr(explanation.get('previous_value'))} to "
        f"{_fmt_pkr(explanation.get('current_value'))} "
        f"(absolute change {_fmt_pkr(explanation.get('absolute_change'))}; {pct_txt}) "
        f"in FY{explanation.get('financial_year')} vs FY{explanation.get('previous_financial_year')}. "
        f"Phase 2 classification remains {explanation.get('anomaly_classification')}."
    )


def _historical_comparison_text(explanation: dict[str, Any]) -> str:
    return (
        f"Historical comparison: movement evaluated against the company's own prior-year "
        f"observation (FY{explanation.get('previous_financial_year')} → "
        f"FY{explanation.get('financial_year')}) under reporting basis "
        f"{explanation.get('reporting_basis')}. Phase 5 explanation class is "
        f"{explanation.get('explanation_classification')} "
        f"(evidence strength: {explanation.get('evidence_strength')})."
    )


def interpret_one(
    explanation: dict[str, Any],
    *,
    all_explanations: list[dict[str, Any]],
    contributions_by_exp: dict[str, list[dict[str, Any]]],
    relationships_by_exp: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Return zero or more interpretation rows for one Phase 5 explanation."""
    eid = explanation["explanation_id"]
    ticker = explanation["ticker"]
    basis = explanation["reporting_basis"]
    fy = int(explanation["financial_year"])
    metric = explanation["target_metric"]
    direction = (explanation.get("change_direction") or "").upper()
    a_class = explanation["anomaly_classification"]
    e_class = explanation["explanation_classification"]

    contribs = contributions_by_exp.get(eid, [])
    rels = relationships_by_exp.get(eid, [])
    has_conflict = int(explanation.get("conflict_count") or 0) > 0

    # Exclusions / insufficient gates
    if a_class not in {"ANOMALOUS", "WATCH"}:
        return []

    if e_class == "INSUFFICIENT_EVIDENCE":
        sev, sev_reason = assign_severity(
            anomaly_classification=a_class,
            explanation_classification=e_class,
            impact_category=CAT_INSUFFICIENT,
            has_conflict=has_conflict,
        )
        return [
            _row(
                explanation,
                interpretation_id=f"IMP::{eid}::INSUFF",
                rule_id="IMP_INSUFFICIENT_V1",
                category=CAT_INSUFFICIENT,
                implication=(
                    "Available Phase 5 evidence is insufficient to support a defensible "
                    "financial impact interpretation. Missing observations are not treated as zero."
                ),
                severity=sev,
                severity_reason=sev_reason,
                contributions=contribs,
                relationships=rels,
                evidence_completeness=EVIDENCE_INSUFFICIENT,
            )
        ]

    if explanation.get("previous_value") is None or explanation.get("current_value") is None:
        sev, sev_reason = assign_severity(
            anomaly_classification=a_class,
            explanation_classification=e_class,
            impact_category=CAT_INSUFFICIENT,
            has_conflict=has_conflict,
        )
        return [
            _row(
                explanation,
                interpretation_id=f"IMP::{eid}::MISSING_VALUES",
                rule_id="IMP_MISSING_VALUES_V1",
                category=CAT_INSUFFICIENT,
                implication=(
                    "Current or previous values are missing; no impact interpretation is generated "
                    "from fabricated figures."
                ),
                severity=sev,
                severity_reason=sev_reason,
                contributions=contribs,
                relationships=rels,
                evidence_completeness=EVIDENCE_INSUFFICIENT,
            )
        ]

    candidates = rules_for(metric, direction)
    if not candidates:
        sev, sev_reason = assign_severity(
            anomaly_classification=a_class,
            explanation_classification=e_class,
            impact_category=CAT_NO_RULE,
            has_conflict=has_conflict,
        )
        return [
            _row(
                explanation,
                interpretation_id=f"IMP::{eid}::NO_RULE",
                rule_id="IMP_NO_RULE_V1",
                category=CAT_NO_RULE,
                implication=(
                    f"No deterministic impact rule is registered for metric '{metric}' "
                    f"with direction '{direction}'."
                ),
                severity=sev,
                severity_reason=sev_reason,
                contributions=contribs,
                relationships=rels,
                evidence_completeness=_evidence_completeness(
                    explanation=explanation, contributions=contribs, relationships=rels
                ),
            )
        ]

    # Prefer context-enriched rules when prerequisites met; avoid double-counting
    # the same category from a generic + context rule.
    selected = []
    context_fired_categories: set[str] = set()
    for rule in candidates:
        if rule.requires_context_metric_decrease:
            ok = context_metric_decreased(
                company_id=explanation["company_id"],
                reporting_basis=basis,
                financial_year=fy,
                metric=rule.requires_context_metric_decrease,
                peer_explanations=all_explanations,
            )
            if not ok:
                continue
            context_fired_categories.add(rule.category)
            selected.append(rule)

    for rule in candidates:
        if rule.requires_context_metric_decrease:
            continue
        # Skip generic rule if a context rule already covers same category
        if rule.category in context_fired_categories:
            continue
        selected.append(rule)

    # Deduplicate categories: one interpretation per category per anomaly
    by_cat: dict[str, Any] = {}
    for rule in selected:
        # Prefer context-specific rule_id if both somehow remain
        prev = by_cat.get(rule.category)
        if prev is None or (
            rule.requires_context_metric_decrease
            and not prev.requires_context_metric_decrease
        ):
            by_cat[rule.category] = rule

    # Working-capital tag: AR increase already has RECEIVABLES; also allow WC if
    # supportive OCF association exists — but do not double-count into two rows
    # unless categories differ. AR uses RECEIVABLES only.
    # Inventory uses INVENTORY; optional WC only when no inventory rule — skip.

    rows: list[dict[str, Any]] = []
    for category, rule in sorted(by_cat.items(), key=lambda x: x[0]):
        # Conflicting indicators note
        conflict_note = ""
        if has_conflict:
            conflict_note = (
                " Conflicting Phase 4/5 evidence was retained; impact remains potential only."
            )
        # Supportive association context (non-causal)
        assoc = [
            r
            for r in rels
            if r.get("classification")
            in {"STRONG_ASSOCIATION", "MODERATE_ASSOCIATION", "TEMPORAL_ASSOCIATION"}
        ]
        assoc_note = ""
        if assoc:
            names = ", ".join(
                sorted({r.get("relationship_id") or "" for r in assoc if r.get("relationship_id")})
            )
            assoc_note = (
                f" Related cross-statement association evidence ({names}) provides context "
                f"only and must not be read as causation."
            )

        # Contribution note without claiming complete bridge when partial
        contrib_note = ""
        if contribs:
            p3 = explanation.get("phase3_classification")
            if p3 == "PARTIAL_MATHEMATICAL":
                contrib_note = (
                    " Partial mathematical contributions describe incomplete composition only."
                )
            elif p3 == "DIRECT_MATHEMATICAL":
                contrib_note = (
                    " Reconciled mathematical contributions describe accounting composition, "
                    "not external business cause."
                )

        implication = rule.implication_template + assoc_note + contrib_note + conflict_note

        sev, sev_reason = assign_severity(
            anomaly_classification=a_class,
            explanation_classification=e_class,
            impact_category=category,
            has_conflict=has_conflict,
        )

        rows.append(
            _row(
                explanation,
                interpretation_id=f"IMP::{eid}::{rule.rule_id}",
                rule_id=rule.rule_id,
                category=category,
                implication=implication,
                severity=sev,
                severity_reason=sev_reason,
                contributions=contribs,
                relationships=rels,
                evidence_completeness=_evidence_completeness(
                    explanation=explanation, contributions=contribs, relationships=rels
                ),
            )
        )

    # Conflicting same-year revenue decline + opex increase → already separate rows.
    # Explicit combo note as separate relationship evidence only when both exist:
    if metric == "administrative_expenses" and direction == "INCREASE":
        if context_metric_decreased(
            company_id=explanation["company_id"],
            reporting_basis=basis,
            financial_year=fy,
            metric="revenue",
            peer_explanations=all_explanations,
        ):
            # Augment operating cost row if present
            for r in rows:
                if r["impact_category"] == "OPERATING_COST_PRESSURE":
                    r["explanation"] = (
                        r["explanation"]
                        + " Same-year revenue decline co-occurs, which may compound "
                        "profitability pressure; co-occurrence is not causation."
                    )
                    r["limitations"] = (
                        r["limitations"]
                        + " | Combined revenue+expense pattern is contextual only."
                    )

    return rows


def _row(
    explanation: dict[str, Any],
    *,
    interpretation_id: str,
    rule_id: str,
    category: str,
    implication: str,
    severity: str,
    severity_reason: str,
    contributions: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    evidence_completeness: str,
) -> dict[str, Any]:
    facts = _observed_facts_text(explanation)
    hist = _historical_comparison_text(explanation)
    evidence_ids = [explanation["explanation_id"], explanation["anomaly_id"]]
    if explanation.get("change_id"):
        evidence_ids.append(explanation["change_id"])
    if explanation.get("phase3_analysis_id"):
        evidence_ids.append(explanation["phase3_analysis_id"])
    evidence_ids.extend(c.get("contribution_id") for c in contributions if c.get("contribution_id"))
    evidence_ids.extend(
        r.get("relationship_result_id") for r in relationships if r.get("relationship_result_id")
    )
    if explanation.get("stage_b_observation_ids"):
        evidence_ids.extend(
            x for x in str(explanation["stage_b_observation_ids"]).split(",") if x
        )

    limitations = [
        "Potential implication only — not a proven causal outcome.",
        "No fabricated values; missing data is not treated as zero.",
        "Cross-statement associations are not accounting identities or causation.",
        "Pearson correlation is not used in this phase.",
        f"Severity rule: {severity_reason}",
    ]
    if explanation.get("phase3_classification") == "PARTIAL_MATHEMATICAL":
        limitations.append("Partial contribution bridges remain explicitly incomplete.")
    if int(explanation.get("conflict_count") or 0) > 0:
        limitations.append("Conflicting indicators were retained, not discarded.")

    return {
        "interpretation_id": interpretation_id,
        "rule_id": rule_id,
        "explanation_id": explanation["explanation_id"],
        "anomaly_id": explanation["anomaly_id"],
        "change_id": explanation.get("change_id"),
        "company_id": explanation["company_id"],
        "ticker": explanation["ticker"],
        "reporting_basis": explanation["reporting_basis"],
        "financial_year": explanation["financial_year"],
        "previous_financial_year": explanation.get("previous_financial_year"),
        "period_label": f"FY{explanation['financial_year']}",
        "target_metric": explanation["target_metric"],
        "anomaly_classification": explanation["anomaly_classification"],
        "anomaly_score": explanation.get("anomaly_score"),
        "change_direction": explanation.get("change_direction"),
        "previous_value": explanation.get("previous_value"),
        "current_value": explanation.get("current_value"),
        "absolute_change": explanation.get("absolute_change"),
        "percentage_change": explanation.get("percentage_change"),
        "percentage_change_valid": explanation.get("percentage_change_valid"),
        "phase5_explanation_classification": explanation.get("explanation_classification"),
        "phase3_classification": explanation.get("phase3_classification"),
        "impact_category": category,
        "impact_severity": severity,
        "severity_reason": severity_reason,
        "observed_facts": facts,
        "historical_comparison": hist,
        "explanation": implication,
        "combined_narrative": f"{facts} {hist} Potential implication: {implication}",
        "supporting_evidence_ids": ",".join(str(x) for x in evidence_ids if x),
        "evidence_completeness": evidence_completeness,
        "contribution_count": len(contributions),
        "relationship_count": len(relationships),
        "conflict_count": explanation.get("conflict_count") or 0,
        "causation_asserted": False,
        "limitations": " | ".join(limitations),
        "currency": explanation.get("currency") or "PKR",
        "unit": explanation.get("unit") or "analysis_value_pkr",
    }


def run_phase6_interpretation(
    *,
    verify_freeze: bool = True,
    company_tracks: dict[str, str] | None = None,
    phase5_dir: Path | None = None,
) -> dict[str, Any]:
    freeze_info = verify_prior_phases() if verify_freeze else {}
    tracks = company_tracks or APPROVED_TRACKS
    p5 = Path(phase5_dir) if phase5_dir else None
    explanations_path = (p5 / "explanations.json") if p5 else PHASE5_EXPLANATIONS_JSON
    contrib_path = (p5 / "explanation_contributions.csv") if p5 else PHASE5_CONTRIBUTIONS_CSV
    rel_path = (p5 / "explanation_relationships.csv") if p5 else PHASE5_RELATIONSHIPS_CSV
    summary_path = (p5 / "summary.json") if p5 else PHASE5_SUMMARY_JSON

    explanations = _load_json(explanations_path)["explanations"]
    contrib_rows = _load_csv(contrib_path)
    rel_rows = _load_csv(rel_path)
    phase5_summary = _load_json(summary_path)

    contributions_by_exp: dict[str, list[dict[str, Any]]] = {}
    for c in contrib_rows:
        contributions_by_exp.setdefault(c["explanation_id"], []).append(c)

    relationships_by_exp: dict[str, list[dict[str, Any]]] = {}
    for r in rel_rows:
        relationships_by_exp.setdefault(r["explanation_id"], []).append(r)

    # Filter approved tracks / basis
    eligible: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    for e in explanations:
        expected = tracks.get(e["ticker"])
        if expected is None:
            exclusions.append(
                {
                    "explanation_id": e["explanation_id"],
                    "ticker": e["ticker"],
                    "financial_year": e["financial_year"],
                    "target_metric": e["target_metric"],
                    "exclusion_reason": "ticker_not_in_approved_tracks",
                }
            )
            continue
        if e["reporting_basis"] != expected:
            exclusions.append(
                {
                    "explanation_id": e["explanation_id"],
                    "ticker": e["ticker"],
                    "financial_year": e["financial_year"],
                    "target_metric": e["target_metric"],
                    "exclusion_reason": f"reporting_basis_mismatch expected={expected}",
                }
            )
            continue
        eligible.append(e)

    eligible.sort(
        key=lambda x: (
            x["ticker"],
            x["reporting_basis"],
            int(x["financial_year"]),
            x["target_metric"],
        )
    )

    interpretations: list[dict[str, Any]] = []
    for e in eligible:
        interpretations.extend(
            interpret_one(
                e,
                all_explanations=eligible,
                contributions_by_exp=contributions_by_exp,
                relationships_by_exp=relationships_by_exp,
            )
        )

    # Deterministic order
    interpretations.sort(key=lambda r: r["interpretation_id"])

    cat_counts = Counter(i["impact_category"] for i in interpretations)
    sev_counts = Counter(i["impact_severity"] for i in interpretations)
    insuff = sum(1 for i in interpretations if i["impact_category"] == CAT_INSUFFICIENT)
    interpreted_anomalies = {
        i["anomaly_id"]
        for i in interpretations
        if i["impact_category"] not in {CAT_INSUFFICIENT, CAT_NO_RULE}
    }
    periods = sorted(
        {
            (i["ticker"], int(i["financial_year"]), i["reporting_basis"])
            for i in interpretations
        }
    )

    evidence_trace_ok = all(
        bool(i.get("supporting_evidence_ids")) for i in interpretations
    )
    causation_ok = all(i.get("causation_asserted") is False for i in interpretations)

    validation = _validation_checks(
        explanations=eligible,
        interpretations=interpretations,
        phase5_summary=phase5_summary,
        evidence_trace_ok=evidence_trace_ok,
        causation_ok=causation_ok,
        approved_tracks=tracks,
    )

    summary = {
        "phase": "cause_identification_phase6_financial_impact",
        "brief_label": "Financial Impact Interpretation (CCAI-titled brief; Cause ID Phase 6)",
        "companies_processed": sorted(tracks.keys()),
        "companies_count": len(tracks),
        "company_tracks": dict(tracks),
        "periods_evaluated": len(periods),
        "eligible_anomalies": len(eligible),
        "interpretations_generated": len(interpretations),
        "anomalies_with_applicable_impact": len(interpreted_anomalies),
        "insufficient_evidence_cases": insuff,
        "no_rule_cases": cat_counts.get(CAT_NO_RULE, 0),
        "impact_category_counts": dict(sorted(cat_counts.items())),
        "severity_counts": dict(sorted(sev_counts.items())),
        "exclusions_count": len(exclusions),
        "evidence_traceability_pass": evidence_trace_ok,
        "no_causation_asserted": causation_ok,
        "validation_pass": all(v["status"] == "PASS" for v in validation),
        "validation_checks": len(validation),
        "phase5_explanations_expected": phase5_summary.get("explanations_assembled"),
    }

    coverage = {
        "companies_evaluated": sorted(tracks.keys()),
        "periods_evaluated": [
            {"ticker": t, "financial_year": fy, "reporting_basis": b}
            for t, fy, b in periods
        ],
        "eligible_anomalies": len(eligible),
        "successfully_interpreted_anomalies": len(interpreted_anomalies),
        "insufficient_evidence_cases": insuff,
        "impact_categories_represented": sorted(
            c for c in cat_counts if c in ADVERSE_CATEGORIES or c == CAT_WORKING_CAPITAL
        ),
        "all_categories_present": sorted(cat_counts.keys()),
        "evidence_completeness_counts": dict(
            Counter(i["evidence_completeness"] for i in interpretations)
        ),
        "excluded_records": exclusions,
    }

    return {
        "summary": summary,
        "coverage": coverage,
        "interpretations": interpretations,
        "exclusions": exclusions,
        "validation_checks": validation,
        "freeze": freeze_info,
    }


def _validation_checks(
    *,
    explanations: list[dict[str, Any]],
    interpretations: list[dict[str, Any]],
    phase5_summary: dict[str, Any],
    evidence_trace_ok: bool,
    causation_ok: bool,
    approved_tracks: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    tracks = approved_tracks or APPROVED_TRACKS

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append(
            {
                "check_id": f"P6V{len(checks)+1:02d}",
                "check_name": name,
                "status": "PASS" if ok else "FAIL",
                "detail": detail,
            }
        )

    add(
        "eligible_matches_phase5",
        len(explanations) == int(phase5_summary.get("explanations_assembled") or -1),
        f"eligible={len(explanations)} phase5={phase5_summary.get('explanations_assembled')}",
    )
    add(
        "phase2_classes_preserved",
        all(i["anomaly_classification"] in {"ANOMALOUS", "WATCH"} for i in interpretations),
        "all interpretation anomaly classes are ANOMALOUS|WATCH",
    )
    ids = [i["interpretation_id"] for i in interpretations]
    add("unique_interpretation_ids", len(ids) == len(set(ids)), f"n={len(ids)}")
    add("evidence_traceability", evidence_trace_ok, "all rows have supporting_evidence_ids")
    add("no_causation_asserted", causation_ok, "causation_asserted is False everywhere")

    # No double-count: same explanation_id + impact_category unique
    pairs = [(i["explanation_id"], i["impact_category"]) for i in interpretations]
    add(
        "no_double_count_category_per_anomaly",
        len(pairs) == len(set(pairs)),
        f"pairs={len(pairs)} unique={len(set(pairs))}",
    )

    # Severity never ELEVATED without ANOMALOUS
    bad_sev = [
        i
        for i in interpretations
        if i["impact_severity"] == "ELEVATED" and i["anomaly_classification"] != "ANOMALOUS"
    ]
    add("elevated_requires_anomalous", len(bad_sev) == 0, f"bad={len(bad_sev)}")

    # Insufficient has NOT_ASSIGNED severity
    bad_ins = [
        i
        for i in interpretations
        if i["impact_category"] == CAT_INSUFFICIENT
        and i["impact_severity"] != SEVERITY_NOT_ASSIGNED
    ]
    add("insufficient_severity_not_assigned", len(bad_ins) == 0, f"bad={len(bad_ins)}")

    forbidden = [
        "customers failed to pay",
        "definitively caused",
        "proves fraud",
        "accounting fraud",
        "liquidity crisis confirmed",
    ]
    hits = 0
    for i in interpretations:
        text = (i.get("explanation") or "").lower()
        if any(f in text for f in forbidden):
            hits += 1
    add("no_forbidden_causal_language", hits == 0, f"hits={hits}")

    # Reporting basis
    basis_bad = [
        i
        for i in interpretations
        if tracks.get(i["ticker"]) != i["reporting_basis"]
    ]
    add("reporting_basis_ok", len(basis_bad) == 0, f"bad={len(basis_bad)}")

    return checks
