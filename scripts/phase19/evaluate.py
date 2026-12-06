"""
Phase 19 evaluation helpers.

All functions are read-only with respect to Phase 13–18 artefacts. Experiments
operate on in-memory copies only.
"""
from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from peer_anomaly.detect import RATIO_INPUT_METRICS
from peer_anomaly.statistics import (
    IQR_MULTIPLIER,
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
    compute_peer_stats,
    score_observation,
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def split_ids(text: str | None) -> list[str]:
    if not text:
        return []
    return [x.strip() for x in str(text).split(";") if x.strip()]


def metric_family(metric: str) -> set[str]:
    """Related metric names for overlap analysis (deterministic, not invented labels)."""
    m = (metric or "").strip()
    families: list[set[str]] = [
        {"revenue", "gross_profit", "gross_profit_margin", "cost_of_sales"},
        {
            "operating_profit",
            "operating_profit_margin",
            "profit_after_tax",
            "net_profit_margin",
            "operating_cash_flow",
            "operating_cash_flow_to_net_profit",
        },
        {
            "current_assets",
            "current_liabilities",
            "current_ratio",
            "quick_ratio",
            "inventory",
            "trade_receivables",
        },
        {
            "debt_to_equity",
            "equity",
            "long_term_borrowings",
            "short_term_borrowings",
            "total_liabilities",
            "finance_cost",
        },
        {"total_assets", "asset_turnover", "capital_expenditure"},
        {"revenue", "trade_receivables"},  # R2 family
    ]
    related = {m} if m else set()
    for fam in families:
        if m in fam:
            related |= fam
    # Expand peer ratios to their input metrics.
    for ratio, inputs in RATIO_INPUT_METRICS.items():
        if m == ratio:
            related |= set(inputs)
            related.add(ratio)
        if m in inputs:
            related.add(ratio)
            related |= set(inputs)
    return related


def peer_quality_row(
    finding: dict[str, str],
    *,
    corpus: str,
    obs_by_id: dict[str, dict[str, str]],
) -> dict[str, str]:
    oids = split_ids(finding.get("source_observation_ids"))
    pages_ok = 0
    for oid in oids:
        obs = obs_by_id.get(oid)
        if obs and obs.get("source_pdf_relative_path") and obs.get("source_pdf_page_number"):
            pages_ok += 1
    n = parse_float(finding.get("peer_group_size")) or 0.0
    methods = int(float(finding.get("method_agreement_count") or 0) or 0)
    loo_note = finding.get("status_detail") or ""
    limitations: list[str] = []
    if n < 3:
        limitations.append("loo_peer_n_lt_3_elevated_false_positive_risk")
    elif n < 4:
        limitations.append("small_peer_sample_n_lt_4")
    if methods == 1:
        limitations.append("single_method_flag_only")
    if "leave_one_out_peers_lt_3" in loo_note:
        limitations.append("explicit_loo_lt_3_status_detail")
    track = finding.get("peer_track") or ""
    if track == "extended_n3_strict":
        limitations.append("extended_n3_track_requires_method_agreement")
    basis = finding.get("reporting_basis") or finding.get("peer_basis_key") or ""
    if basis == "standalone":
        limitations.append("standalone_harmonized_peer_key_separate_or_unconsolidated_inputs")
    mad = parse_float(finding.get("peer_group_mad"))
    if mad == 0:
        limitations.append("zero_mad_modified_z_unreliable")
    stdev = parse_float(finding.get("peer_group_stdev"))
    if stdev is not None and stdev == 0:
        limitations.append("zero_stdev_classic_z_unreliable")

    # Heuristic statistical meaningfulness (not fraud claim).
    if methods >= 2 and n >= 4:
        meaningful = "defensible_multi_method_adequate_sample"
    elif methods >= 2 and n >= 3:
        meaningful = "multi_method_but_small_sample"
    elif methods == 1 and n >= 4:
        meaningful = "single_method_adequate_sample_weaker"
    else:
        meaningful = "weak_statistical_support"

    evidence = "complete" if oids and pages_ok == len(oids) else "partial" if oids else "missing"
    return {
        "corpus": corpus,
        "finding_id": finding.get("anomaly_id") or finding.get("finding_id") or "",
        "company_id": finding.get("company_id", ""),
        "company_name": finding.get("company_name", ""),
        "financial_year": str(finding.get("financial_year", "")),
        "industry": finding.get("peer_sector") or finding.get("sector") or "",
        "peer_group_id": finding.get("peer_group_id", ""),
        "peer_company_ids": finding.get("peer_company_ids", ""),
        "metric": finding.get("financial_metric") or finding.get("metric_name") or "",
        "company_value": finding.get("observed_value", ""),
        "peer_benchmark_median": finding.get("peer_group_median", ""),
        "peer_mean": finding.get("peer_group_mean", ""),
        "deviation_signed": finding.get("deviation_signed")
        or finding.get("deviation_magnitude")
        or "",
        "statistical_methods": finding.get("methods_flagged", ""),
        "method_agreement_count": str(methods),
        "sample_size_loo_peers": finding.get("peer_group_size", ""),
        "full_group_size": finding.get("full_group_size_including_self", ""),
        "reporting_basis": basis,
        "currency": finding.get("currency", "PKR"),
        "z_score": finding.get("z_score", ""),
        "modified_z_score": finding.get("modified_z_score", ""),
        "iqr_flag": finding.get("iqr_flag", ""),
        "supporting_observation_ids": ";".join(oids),
        "evidence_status": evidence,
        "statistical_meaningfulness": meaningful,
        "fraud_claim": "none_not_applicable",
        "limitations": ";".join(limitations) if limitations else "none_recorded",
    }


def cross_quality_row(
    finding: dict[str, str],
    *,
    corpus: str,
    obs_by_id: dict[str, dict[str, str]],
) -> dict[str, str]:
    rule = finding.get("rule_id") or finding.get("rule_or_metric_id") or finding.get("financial_metric") or ""
    status = finding.get("detection_status") or finding.get("original_status") or ""
    severity = finding.get("severity") or finding.get("original_severity") or ""
    oids = split_ids(finding.get("source_observation_ids"))
    if not oids:
        # Phase 13 cross results may store evidence differently
        for key in ("observation_ids", "source_observation_id"):
            oids.extend(split_ids(finding.get(key)))
    pages_ok = sum(
        1
        for oid in oids
        if (obs := obs_by_id.get(oid))
        and obs.get("source_pdf_relative_path")
        and obs.get("source_pdf_page_number")
    )
    accounting_notes = {
        "R1": "PAT vs OCF divergence can be legitimate (WC timing, non-cash items); heuristic growth thresholds",
        "R2": "Receivables outpacing revenue may reflect credit policy or sales mix, not misstatement",
        "R3": "Inventory vs COS sensitive to classification and seasonality",
        "R4": "Borrowings vs finance cost ignores rate changes, capitalization, FX",
        "R5": "Capex vs total-assets proxy only; PPE/depreciation/disposals unavailable",
        "R6": "Accounting identity; residual may be rounding or incomplete components",
    }
    rule_key = rule if rule in accounting_notes else (rule.split("_")[0] if rule else "")
    note = accounting_notes.get(rule_key) or accounting_notes.get(rule[:2], "rule_specific_notes_unavailable")
    mathematically_valid = "yes" if rule_key in {"R1", "R2", "R3", "R4", "R6"} else "proxy" if rule_key == "R5" else "unknown"
    economically_meaningful = (
        "conditional_yes_with_caveats"
        if rule_key in {"R1", "R2", "R3", "R4", "R6"}
        else "weak_proxy"
        if rule_key == "R5"
        else "unknown"
    )
    genuine_vs_normal = "cannot_distinguish_without_ground_truth"
    if status in {"detected_inconsistency", "potential_inconsistency"}:
        signal = "flagged_relationship"
    else:
        signal = status or "unknown"
    return {
        "corpus": corpus,
        "finding_id": finding.get("anomaly_id") or finding.get("result_id") or finding.get("finding_id") or finding.get("source_finding_id") or "",
        "company_id": finding.get("company_id", ""),
        "financial_year": str(finding.get("financial_year", "")),
        "reporting_basis": finding.get("reporting_basis", ""),
        "rule_id": rule,
        "detection_status": status,
        "severity": severity,
        "direction": finding.get("anomaly_direction") or finding.get("direction") or "",
        "condition": finding.get("condition") or finding.get("status_detail") or "",
        "mathematically_valid": mathematically_valid,
        "economically_meaningful": economically_meaningful,
        "supported_by_observations": "yes" if oids else "unknown_or_via_unified_evidence",
        "sensitive_to_classification": "yes",
        "affected_by_missing_data": "yes_if_growth_inputs_missing",
        "genuine_vs_normal_accounting": genuine_vs_normal,
        "supporting_observation_ids": ";".join(oids),
        "evidence_pages_ok": str(pages_ok),
        "accounting_limitation_note": note,
        "signal_class": signal,
        "fraud_claim": "none_not_applicable",
    }


def historical_quality_row(
    finding: dict[str, str],
    *,
    corpus: str,
    obs_by_id: dict[str, dict[str, str]],
) -> dict[str, str]:
    oids = split_ids(finding.get("source_observation_ids"))
    pages_ok = sum(
        1
        for oid in oids
        if (obs := obs_by_id.get(oid))
        and obs.get("source_pdf_relative_path")
        and obs.get("source_pdf_page_number")
    )
    pct = parse_float(finding.get("percent_change") or finding.get("observed_value"))
    methods = int(float(finding.get("method_agreement_count") or 0) or 0)
    pool = parse_float(finding.get("peer_group_size") or finding.get("change_pool_size")) or 0.0
    limitations: list[str] = []
    if pct is not None and abs(pct) >= 1.0:
        limitations.append("extreme_abs_pct_change_ge_100pct_may_be_one_off_or_base_effect")
    if pct is not None and abs(pct) >= 5.0:
        limitations.append("extreme_abs_pct_change_ge_500pct_base_near_zero_risk")
    if methods < 2:
        limitations.append("below_preferred_multi_method_agreement")
    if pool and pool < 6:
        limitations.append("change_pool_below_design_min_6")
    # Sign-change / near-zero not always available on finding row
    if finding.get("prior_value") in {"0", "0.0"} or finding.get("limitation_detail"):
        limitations.append(finding.get("limitation_detail") or "prior_zero_or_recorded_limitation")

    robustness = (
        "stronger_multi_method_with_abs_floor"
        if methods >= 2
        else "weaker_single_method"
    )
    return {
        "corpus": corpus,
        "finding_id": finding.get("anomaly_id") or finding.get("finding_id") or finding.get("source_finding_id") or "",
        "company_id": finding.get("company_id", ""),
        "financial_year": str(finding.get("financial_year", "")),
        "reporting_basis": finding.get("reporting_basis", ""),
        "metric": finding.get("financial_metric") or finding.get("metric_name") or "",
        "percent_change": finding.get("percent_change") or finding.get("observed_value") or "",
        "peer_sector_pool": finding.get("peer_sector", ""),
        "change_pool_size": finding.get("peer_group_size") or finding.get("change_pool_size") or "",
        "methods_flagged": finding.get("methods_flagged") or finding.get("detection_method") or "",
        "method_agreement_count": str(methods),
        "z_score": finding.get("z_score", ""),
        "modified_z_score": finding.get("modified_z_score", ""),
        "supporting_observation_ids": ";".join(oids),
        "evidence_pages_ok": str(pages_ok),
        "pct_change_misleading_risk": "elevated" if pct is not None and abs(pct) >= 1.0 else "typical",
        "robustness_assessment": robustness,
        "one_off_vs_structural": "cannot_distinguish_without_event_context",
        "fraud_claim": "none_not_applicable",
        "limitations": ";".join(limitations) if limitations else "none_recorded",
    }


def build_finding_relationships(
    items: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """
    items: list of {finding_id, company_id, year, detector, metrics:set, oids:set}
    """
    by_cy: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        by_cy[(it["company_id"], str(it["year"]))].append(it)

    rows: list[dict[str, str]] = []
    for (company, year), group in sorted(by_cy.items()):
        if len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                shared_oids = sorted(a["oids"] & b["oids"])
                shared_metrics = sorted(a["metrics"] & b["metrics"])
                fam_a: set[str] = set()
                fam_b: set[str] = set()
                for m in a["metrics"]:
                    fam_a |= metric_family(m)
                for m in b["metrics"]:
                    fam_b |= metric_family(m)
                related_metrics = sorted(fam_a & fam_b)
                if shared_oids:
                    klass = "shared_observation_ids"
                elif shared_metrics:
                    klass = "same_metric_multi_detector"
                elif related_metrics:
                    klass = "related_metric_family"
                elif a["detector"] != b["detector"]:
                    klass = "same_company_year_independent_detectors"
                else:
                    klass = "same_company_year_same_detector"
                # Skip weak same-detector unrelated pairs unless same metric
                if klass == "same_company_year_same_detector" and not shared_metrics:
                    continue
                if (
                    klass == "same_company_year_independent_detectors"
                    and not related_metrics
                    and not shared_oids
                ):
                    # still record as co-occurring company-year signals
                    pass
                rows.append(
                    {
                        "company_id": company,
                        "financial_year": year,
                        "finding_id_a": a["finding_id"],
                        "finding_id_b": b["finding_id"],
                        "detector_a": a["detector"],
                        "detector_b": b["detector"],
                        "shared_observation_ids": ";".join(shared_oids),
                        "shared_metrics": ";".join(shared_metrics),
                        "related_metrics": ";".join(related_metrics[:20]),
                        "relationship_classification": klass,
                        "relationship_explanation": _explain_relationship(klass, a, b, shared_oids, related_metrics),
                        "action": "preserve_both_findings",
                    }
                )
    return rows


def _explain_relationship(
    klass: str,
    a: dict[str, Any],
    b: dict[str, Any],
    shared_oids: list[str],
    related_metrics: list[str],
) -> str:
    if klass == "shared_observation_ids":
        return (
            f"Findings share source observation(s) ({len(shared_oids)}); "
            "likely overlapping evidence of a related underlying event."
        )
    if klass == "same_metric_multi_detector":
        return "Same metric flagged by different detectors; complementary views, not automatic duplicates."
    if klass == "related_metric_family":
        return (
            "Metrics belong to a related financial family "
            f"({', '.join(related_metrics[:8])}); may reflect one economic event."
        )
    if klass == "same_company_year_independent_detectors":
        return "Same company-year, different detectors without shared metrics; treat as independent unless event review links them."
    return "Same detector co-occurrence within company-year."


def severity_audit_row(finding: dict[str, str], *, corpus: str, detector: str) -> dict[str, str]:
    sev = finding.get("severity") or finding.get("original_severity") or ""
    methods = int(float(finding.get("method_agreement_count") or 0) or 0)
    n = parse_float(finding.get("peer_group_size")) or 0.0
    z = parse_float(finding.get("z_score"))
    mz = parse_float(finding.get("modified_z_score"))
    deviation = parse_float(finding.get("deviation_signed") or finding.get("deviation_magnitude"))

    if detector == "cross_statement":
        basis = "rule_threshold_heuristic_high_medium_none"
        accounts_for_sample = "no_peer_sample_not_applicable"
        accounts_for_dq = "partial_via_insufficient_evidence_status"
        comparable = "within_cross_rules_only"
    elif detector == "peer_relative":
        basis = "method_agreement_and_dispersion_flags_not_calibrated_risk_score"
        accounts_for_sample = "partial_via_min_group_and_n3_agreement_rule"
        accounts_for_dq = "no_explicit_data_quality_penalty_in_severity"
        comparable = "ordinal_flags_not_numeric_risk_across_metrics"
        if not sev:
            sev = "multi_method" if methods >= 2 else "single_or_unspecified"
    else:
        basis = "method_agreement_with_abs_pct_floor_heuristic"
        accounts_for_sample = "partial_via_min_change_pool"
        accounts_for_dq = "no_explicit_data_quality_penalty_in_severity"
        comparable = "ordinal_flags_not_calibrated_predictive_risk"
        if not sev:
            sev = "multi_method" if methods >= 2 else "single_or_unspecified"

    magnitude_aligned = "unknown"
    if detector == "peer_relative" and (z is not None or mz is not None or deviation is not None):
        strong = (z is not None and abs(z) >= 3) or (mz is not None and abs(mz) >= 5)
        if methods >= 2 and strong:
            magnitude_aligned = "roughly_aligned_strong_deviation_multi_method"
        elif methods >= 2:
            magnitude_aligned = "multi_method_moderate_or_mixed_magnitude"
        else:
            magnitude_aligned = "single_method_magnitude_not_severity_calibrated"

    return {
        "corpus": corpus,
        "finding_id": finding.get("anomaly_id") or finding.get("finding_id") or finding.get("source_finding_id") or "",
        "detector": detector,
        "recorded_severity": sev,
        "severity_basis": basis,
        "accounts_for_deviation_magnitude": magnitude_aligned,
        "accounts_for_data_quality": accounts_for_dq,
        "accounts_for_sample_size": accounts_for_sample,
        "related_findings_inflate_risk": "possible_if_company_year_scores_summed_without_dedup",
        "severity_definition_clarity": "labels_exist_but_not_validated_predictive_risk",
        "comparable_across_detectors": comparable,
        "ground_truth_calibrated": "no",
        "classification": "heuristic_severity_not_validated_fraud_risk",
        "sample_size": str(int(n)) if n else finding.get("peer_group_size", ""),
        "method_agreement_count": str(methods),
        "unsupported_assumptions": "threshold_cutoffs_are_conventional_not_pakistan_market_calibrated",
    }


def evidence_audit_row(
    finding: dict[str, str],
    *,
    corpus: str,
    detector: str,
    obs_by_id: dict[str, dict[str, str]],
    evidence_rows: list[dict[str, str]] | None = None,
) -> dict[str, str]:
    fid = finding.get("anomaly_id") or finding.get("finding_id") or finding.get("source_finding_id") or ""
    oids = split_ids(finding.get("source_observation_ids"))
    if evidence_rows:
        for er in evidence_rows:
            if (er.get("source_finding_id") or er.get("finding_id")) == fid:
                oid = er.get("source_observation_id") or er.get("observation_id") or ""
                if oid and oid not in oids:
                    oids.append(oid)
    issues: list[str] = []
    pages_ok = 0
    company_ok = 0
    year_ok = 0
    for oid in oids:
        obs = obs_by_id.get(oid)
        if not obs:
            issues.append(f"missing_obs_record:{oid}")
            continue
        if obs.get("source_pdf_relative_path") and obs.get("source_pdf_page_number"):
            pages_ok += 1
        else:
            issues.append(f"missing_pdf_fields:{oid}")
        if obs.get("company_id") == finding.get("company_id"):
            company_ok += 1
        else:
            issues.append(f"company_mismatch:{oid}")
        if str(obs.get("financial_year", "")) == str(finding.get("financial_year", "")):
            year_ok += 1
        else:
            # historical may reference prior year obs — note only
            issues.append(f"year_differs_from_finding:{oid}")
    explanation = finding.get("explanation") or ""
    expl_ok = "yes" if explanation and "unavailable" not in explanation.lower() else (
        "partial_or_missing" if not explanation else "mentions_unavailable_sources"
    )
    complete = bool(oids) and pages_ok == len(oids) and company_ok == len(oids)
    return {
        "corpus": corpus,
        "finding_id": fid,
        "detector": detector,
        "source_observation_count": str(len(oids)),
        "obs_with_pdf_page": str(pages_ok),
        "company_consistent_count": str(company_ok),
        "year_consistent_count": str(year_ok),
        "evidence_complete": "yes" if complete else "no",
        "explanation_support": expl_ok,
        "visual_pdf_verified": "no_not_performed",
        "issues": ";".join(issues[:12]) if issues else "none",
        "source_observation_ids": ";".join(oids),
    }


def robustness_peer_threshold_experiment(
    peer_anomaly_rows: list[dict[str, str]],
    *,
    experiment_id: str,
    z_threshold: float,
    modified_z_threshold: float,
    iqr_multiplier: float,
    baseline_anomaly_ids: set[str],
) -> dict[str, str]:
    """
    Re-score using stored peer leave-one-out stats fields where available.
    Uses observed_value vs peer mean/stdev/mad/q1/q3 from the frozen row —
    does not rebuild peer groups (avoids silently changing detector config).
    """
    flagged = 0
    retained = 0
    new_only = 0
    lost = 0
    scored = 0
    for row in peer_anomaly_rows:
        value = parse_float(row.get("observed_value"))
        mean = parse_float(row.get("peer_group_mean"))
        med = parse_float(row.get("peer_group_median"))
        stdev = parse_float(row.get("peer_group_stdev"))
        mad = parse_float(row.get("peer_group_mad"))
        q1 = parse_float(row.get("peer_group_q1"))
        q3 = parse_float(row.get("peer_group_q3"))
        n = int(float(row.get("peer_group_size") or 0) or 0)
        if value is None or med is None or q1 is None or q3 is None or n < 2:
            continue
        # Reconstruct PeerStats-like object
        from peer_anomaly.statistics import PeerStats

        stats = PeerStats(
            n=n,
            mean=mean if mean is not None else med,
            median=med,
            stdev=stdev,
            mad=mad if mad is not None else 0.0,
            q1=q1,
            q3=q3,
            iqr=q3 - q1,
            mad_zero=(mad is None or mad == 0.0),
        )
        score = score_observation(
            value,
            stats,
            z_threshold=z_threshold,
            modified_z_threshold=modified_z_threshold,
            iqr_multiplier=iqr_multiplier,
        )
        scored += 1
        fid = row.get("anomaly_id") or ""
        was = fid in baseline_anomaly_ids
        now = score.any_flag and score.detection_status == "anomaly"
        if now:
            flagged += 1
        if was and now:
            retained += 1
        elif now and not was:
            new_only += 1
        elif was and not now:
            lost += 1
    return {
        "experiment_id": experiment_id,
        "experiment_objective": "peer_threshold_sensitivity_on_frozen_loo_stats",
        "baseline_configuration": (
            f"z={Z_SCORE_THRESHOLD},modified_z={MODIFIED_Z_THRESHOLD},iqr={IQR_MULTIPLIER}"
        ),
        "changed_parameter": (
            f"z={z_threshold},modified_z={modified_z_threshold},iqr={iqr_multiplier}"
        ),
        "dataset_scope": "phase14_peer_anomaly_results_rows_with_usable_stats",
        "rows_rescored": str(scored),
        "baseline_anomaly_count": str(len(baseline_anomaly_ids)),
        "experiment_flagged_count": str(flagged),
        "retained_from_baseline": str(retained),
        "new_flags_vs_baseline": str(new_only),
        "lost_from_baseline": str(lost),
        "interpretation": (
            "Lower thresholds increase flags; higher thresholds reduce flags. "
            "Counts reflect heuristic sensitivity only; labelled precision/recall "
            "are not estimated here."
        ),
        "limitations": (
            "Uses stored leave-one-out summary stats; does not rebuild peer membership; "
            "not a labelled false-positive experiment."
        ),
    }


def outlier_influence_experiment(
    peer_anomaly_rows: list[dict[str, str]],
    comparison_rows: list[dict[str, str]],
) -> dict[str, str]:
    """
    For groups with n>=5, drop the most extreme peer (max abs deviation from median)
    and recompute whether the subject would still flag under baseline thresholds.
    """
    by_group: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in comparison_rows:
        gid = row.get("peer_group_id") or ""
        if gid:
            by_group[gid].append(row)

    tested = 0
    still_flag = 0
    lost_flag = 0
    baseline_subjects = {
        r.get("anomaly_id")
        for r in peer_anomaly_rows
        if r.get("is_anomaly") == "yes"
    }
    # Map anomaly to group via peer results
    for row in peer_anomaly_rows:
        if row.get("is_anomaly") != "yes":
            continue
        gid = row.get("peer_group_id") or ""
        members = by_group.get(gid) or []
        if len(members) < 5:
            continue
        values = []
        for m in members:
            v = parse_float(m.get("ratio_value") or m.get("observed_value") or m.get("ratio_value_float"))
            cid = m.get("company_id")
            if v is None or not cid:
                continue
            values.append((cid, v))
        if len(values) < 5:
            continue
        subject = row.get("company_id")
        peer_vals = [(c, v) for c, v in values if c != subject]
        if len(peer_vals) < 4:
            continue
        med = sorted(v for _, v in peer_vals)[len(peer_vals) // 2]
        # drop most extreme peer
        extreme = max(peer_vals, key=lambda cv: abs(cv[1] - med))
        trimmed = [v for c, v in peer_vals if c != extreme[0]]
        subj_val = parse_float(row.get("observed_value"))
        if subj_val is None or len(trimmed) < 3:
            continue
        stats = compute_peer_stats(trimmed)
        score = score_observation(subj_val, stats)
        tested += 1
        if score.any_flag and score.detection_status == "anomaly":
            still_flag += 1
        else:
            lost_flag += 1
    return {
        "experiment_id": "EXP_outlier_influence_drop_extreme_peer",
        "experiment_objective": "assess_whether_one_extreme_peer_drives_flags",
        "baseline_configuration": "phase14_is_anomaly_yes_groups_n>=5",
        "changed_parameter": "drop_single_most_extreme_loo_peer_then_rescore",
        "dataset_scope": "phase14_peer_comparison_where_available",
        "rows_rescored": str(tested),
        "baseline_anomaly_count": str(len(baseline_subjects)),
        "experiment_flagged_count": str(still_flag),
        "retained_from_baseline": str(still_flag),
        "new_flags_vs_baseline": "0",
        "lost_from_baseline": str(lost_flag),
        "interpretation": (
            f"Of {tested} anomalies in n>=5 groups, {lost_flag} lost the flag after "
            f"dropping the most extreme peer; {still_flag} retained."
        ),
        "limitations": (
            "Requires comparison membership rows; groups without them are skipped; "
            "not labelled FP analysis."
        ),
    }


def hist_threshold_experiment(
    hist_rows: list[dict[str, str]],
    *,
    min_abs_pct: float,
) -> dict[str, str]:
    baseline = [r for r in hist_rows if r.get("is_anomaly") == "yes"]
    kept = 0
    for r in baseline:
        pct = parse_float(r.get("percent_change") or r.get("observed_value"))
        if pct is not None and abs(pct) >= min_abs_pct:
            # still would pass floor; methods already satisfied in baseline
            kept += 1
    return {
        "experiment_id": f"EXP_hist_abs_pct_floor_{min_abs_pct}",
        "experiment_objective": "historical_abs_percent_change_floor_sensitivity",
        "baseline_configuration": "min_abs_pct=0.20_with_multi_method_rules",
        "changed_parameter": f"min_abs_pct={min_abs_pct}",
        "dataset_scope": "phase13_historical_anomaly_results_is_anomaly_yes",
        "rows_rescored": str(len(baseline)),
        "baseline_anomaly_count": str(len(baseline)),
        "experiment_flagged_count": str(kept),
        "retained_from_baseline": str(kept),
        "new_flags_vs_baseline": "0_floor_only_filters_existing",
        "lost_from_baseline": str(len(baseline) - kept),
        "interpretation": (
            "Raising the absolute YoY floor removes findings with smaller percent changes; "
            "does not add new findings."
        ),
        "limitations": "Does not re-run pool statistics; filters baseline anomalies only.",
    }


ARCHITECTURE_AUDIT = """# Phase 19 — Architecture and Evaluation-Readiness Audit

Checkpoint: `eb072f6` (GitHub `TaibaRana1/FinSight`).  
Scope: read-only inspection of detection, evidence, and Phase 13–18 artefacts.  
This document does **not** assert that passing unit tests imply scientific correctness.

## 1. System architecture (detection stack)

```
Observations (Phase 5/15 Stage B)
        │
        ▼
Ratios + temporal metrics (Phase 6 / Phase 13 derive)
        │
        ├─► Peer-relative detector (`scripts/peer_anomaly`)
        │     • Group key: peer_sector × FY × reporting_basis × ratio × PKR
        │     • Phase 14: separate|unconsolidated → standalone for grouping only
        │     • Stats: leave-one-out mean/median/stdev/MAD/IQR
        │     • Flags: |Z|≥2, |modified-Z|≥3.5, IQR fences 1.5×
        │     • Provenance: RATIO_INPUT_METRICS → observation IDs (Phase 18 fix)
        │
        ├─► Cross-statement detector (`scripts/cross_statement`)
        │     • Rules R1–R6 (growth gaps / identity / capex–assets proxy)
        │     • Severity: none|medium|high heuristic thresholds
        │
        └─► Historical YoY detector (`scripts/phase13/historical.py`)
              • Pool YoY % changes by sector×metric×basis
              • |%Δ|≥20% floor + Z/mod-Z/IQR; prefer multi-method agreement
```

Eligibility gates (Phase 12B/13/14/16/17) control which companies enter each detector.
Experimental Phase 17 overlays ILP/LUCK without rewriting canonical gates.

## 2. Component readiness for research evaluation

| Component | Artefacts | Eval-ready? | Caveats |
| --- | --- | --- | --- |
| Peer detector | Phase 13/14/17 results | Yes | Small n; single-method flags; cement/textile focus |
| Cross-statement | Phase 13/17 | Yes | Threshold heuristics; R5 is proxy without PPE |
| Historical | Phase 13/17 | Yes | %Δ unstable near zero; industry pools still small |
| Evidence lineage | Phase 13 evidence + Phase 18 remediation | Yes for experimental merged view | Visual PDF re-inspection not done in Phase 18/19 |
| Severity | Labels on cross + method-agreement proxies | Partial | **Not** calibrated fraud risk |
| Ground-truth fraud labels | None | **No** | Do not report precision/recall/F1 |

## 3. Statistical design notes (peer)

- Minimum full group size: 4 (primary); extended n=3 requires ≥2 method agreement.
- Leave-one-out peers can be 2–3 → high false-positive risk explicitly noted in status fields.
- Median/MAD/IQR are appropriate robust choices for small samples; classic Z is outlier-sensitive.
- Extreme peers can distort mean/stdev and IQR fences; Phase 19 tests this via drop-extreme experiment.
- Currency constrained to PKR; period to `current`.

## 4. Accounting design notes (cross)

- R1–R4: economically interpretable but threshold cutoffs (20%/30%/35%/40%) are conventional.
- R5: explicitly **not** a PPE roll-forward; PPE/depreciation/disposals unavailable.
- R6: identity check; residuals may be rounding or incomplete mapping.
- Status vocabulary separates `potential_inconsistency` vs `detected_inconsistency` vs insufficient evidence.

## 5. Historical design notes

- Consecutive-year requirement; missing years excluded (no imputation).
- Absolute 20% floor reduces tiny-change flags.
- Still cannot separate one-off events from structural shifts without narrative context.

## 6. Severity / risk scoring

- Cross: high/medium from rule magnitude bands.
- Peer/historical unified explanations: `multi_method` vs `single_or_unspecified` (agreement count), not a numeric risk score.
- **No ground-truth calibration.** Treat as heuristic triage aids only.

## 7. Evidence / explanations

- Phase 13: 717 evidence rows with PDF pages recorded for explained findings.
- Phase 18: recovered observation IDs for 15 standalone peer findings after basis-harmonization bug.
- Explanations are template-based (deterministic); accuracy depends on provenance completeness.

## 8. Evaluation constraints adopted for Phase 19

1. No fabricated fraud labels or invented precision/recall.
2. Frozen Phase 13–18 paths are checksum-verified, not rewritten.
3. Robustness experiments use in-memory copies / stored LOO stats only.
4. Anomaly ≠ fraud; language in outputs forbids automatic misstatement claims.

## 9. Evaluation corpora

1. **Canonical Phase 13** unified findings (313) + detector detail tables.
2. **Canonical Phase 14** peer anomalies (177 `is_anomaly=yes`).
3. **Experimental Phase 17** findings (52) with Phase 18 remediated evidence overlay for the 15 previously incomplete peer rows.
"""
