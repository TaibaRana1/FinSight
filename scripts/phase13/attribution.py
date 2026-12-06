"""Indicator contribution / attribution tables for Phase 13 findings."""
from __future__ import annotations

from typing import Any


def _split(text: str) -> list[str]:
    if not text:
        return []
    return [p.strip() for p in str(text).replace(",", ";").split(";") if p.strip()]


def build_attribution_rows(
    *,
    peer_results: list[dict[str, str]],
    cross_flagged: list[dict[str, str]],
    hist_anomalies: list[dict[str, str]],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    for r in peer_results:
        if r.get("is_anomaly") != "yes":
            continue
        rows.append(
            {
                "finding_id": r["anomaly_id"],
                "detector": "peer",
                "company_id": r["company_id"],
                "financial_year": r["financial_year"],
                "reporting_basis": r["reporting_basis"],
                "primary_indicator": r.get("financial_metric", ""),
                "supporting_indicators": r.get("financial_metric", ""),
                "current_value": r.get("observed_value", ""),
                "baseline_or_prior_value": r.get("peer_group_median", ""),
                "absolute_change": r.get("deviation_signed", ""),
                "percent_change": "",
                "contributing_rules_or_methods": r.get("methods_flagged", ""),
                "supporting_statement_items": r.get("financial_metric", ""),
                "attribution_notes": (
                    "Peer-relative deviation from leave-one-out peer median; "
                    "ratio inputs documented in Phase 6/13 ratio formulas"
                ),
            }
        )

    for r in cross_flagged:
        vals = r.get("observed_financial_values", "")
        priors = r.get("historical_comparison_values", "")
        rows.append(
            {
                "finding_id": r["anomaly_id"],
                "detector": "cross",
                "company_id": r["company_id"],
                "financial_year": r["financial_year"],
                "reporting_basis": r["reporting_basis"],
                "primary_indicator": r.get("rule_id", ""),
                "supporting_indicators": r.get("relevant_metric_names", ""),
                "current_value": vals,
                "baseline_or_prior_value": priors,
                "absolute_change": "",
                "percent_change": r.get("calculated_growth_rates_and_ratios", ""),
                "contributing_rules_or_methods": (
                    f"{r.get('rule_id','')}:{r.get('rule_name','')};"
                    f"{r.get('detection_condition','')}"
                ),
                "supporting_statement_items": r.get("statement_relationships", ""),
                "attribution_notes": (
                    "Cross-statement rule uses same-basis YoY growth and/or identity checks"
                ),
            }
        )

    for r in hist_anomalies:
        rows.append(
            {
                "finding_id": r["anomaly_id"],
                "detector": "historical",
                "company_id": r["company_id"],
                "financial_year": r["financial_year"],
                "reporting_basis": r["reporting_basis"],
                "primary_indicator": r.get("financial_metric", ""),
                "supporting_indicators": r.get("financial_metric", ""),
                "current_value": r.get("current_value_pkr", ""),
                "baseline_or_prior_value": r.get("prior_value_pkr", ""),
                "absolute_change": r.get("absolute_change_pkr", ""),
                "percent_change": r.get("percent_change", ""),
                "contributing_rules_or_methods": r.get("methods_flagged", ""),
                "supporting_statement_items": r.get("financial_metric", ""),
                "attribution_notes": (
                    "Historical flag from industry-basis YoY change-pool statistics "
                    f"with |Δ| floor={r.get('min_abs_pct_floor','')}"
                ),
            }
        )

    return rows


def build_contribution_summary(attr_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    from collections import Counter

    by_metric: Counter[str] = Counter()
    by_detector: Counter[str] = Counter()
    for r in attr_rows:
        by_detector[r["detector"]] += 1
        for m in _split(r.get("supporting_indicators", "")):
            by_metric[m] += 1
    rows = [
        {"summary_type": "by_detector", "key": k, "count": str(v)}
        for k, v in sorted(by_detector.items())
    ]
    rows.extend(
        {"summary_type": "by_indicator", "key": k, "count": str(v)}
        for k, v in by_metric.most_common()
    )
    return rows
