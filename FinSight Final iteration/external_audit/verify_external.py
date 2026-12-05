"""Verify external-report claims against official FinSight evidence stores."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "initial_verification"))

from rules import (  # noqa: E402
    COMPUTED_METRIC_KEYS,
    SOURCE_FACT_KEYS,
    STATUS_CONTRADICTED,
    STATUS_SUPPORTED,
    STATUS_UNVERIFIABLE,
    expected_to_claim_unit,
    normalize_metric_key,
    tolerance_for_claim,
    unit_compatible,
    values_agree,
)
from verify import EvidenceIndex  # noqa: E402


def _assign_evidence_id(claim: dict[str, Any], index: EvidenceIndex) -> str | None:
    metric_key = normalize_metric_key(claim)
    period = claim.get("period")
    entity = claim.get("entity") or index.entity
    if not metric_key or not period:
        return None
    if metric_key in SOURCE_FACT_KEYS:
        fact = index.get_fact(entity, metric_key, period)
        return fact.get("evidence_id") if fact else None
    if metric_key in COMPUTED_METRIC_KEYS:
        payload = index.get_metric(period, metric_key)
        if payload is None:
            return None
        return f"{entity}-{period}-{metric_key}"
    return None


def prepare_claims_for_verification(
    claims: list[dict[str, Any]],
    index: EvidenceIndex,
    *,
    entity: str | None,
) -> list[dict[str, Any]]:
    prepared = []
    for claim in claims:
        item = dict(claim)
        item["entity"] = item.get("entity") or entity or index.entity
        if not item.get("evidence_id"):
            item["evidence_id"] = _assign_evidence_id(item, index)
        prepared.append(item)
    return prepared


def _normalize_money_claim(claimed_value: float, unit: str) -> tuple[float, str]:
    """Normalize awkward PDF money units into a comparable claim unit."""
    unit_l = (unit or "").lower()
    # Rs 67,473,021,160 as PKR
    if unit_l == "pkr":
        return claimed_value, "PKR"
    # Rs 67,473 million
    if unit_l in {"pkr_million", "pkr million"}:
        return claimed_value, "PKR_million"
    if unit_l in {"pkr_billion", "pkr billion"}:
        return claimed_value, "PKR_billion"
    return claimed_value, unit


def verify_external_claims(
    claims: list[dict[str, Any]],
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
    *,
    entity: str | None = None,
) -> dict[str, Any]:
    index = EvidenceIndex(cleaned, metrics)
    entity = entity or index.entity
    prepared = prepare_claims_for_verification(claims, index, entity=entity)

    results: list[dict[str, Any]] = []
    for claim in prepared:
        metric_key = normalize_metric_key(claim)
        period = claim.get("period")
        unit = claim.get("unit") or ""
        claimed_value = claim.get("claimed_value")
        evidence_id = claim.get("evidence_id")

        base = {
            "claim_id": claim.get("claim_id"),
            "metric": claim.get("metric"),
            "metric_key": metric_key,
            "claimed_value": claimed_value,
            "verified_value": None,
            "unit": unit,
            "period": period,
            "comparison_period": claim.get("comparison_period"),
            "status": STATUS_UNVERIFIABLE,
            "reason": "",
            "evidence_ids": [evidence_id] if evidence_id else [],
            "source": None,
            "pdf_page": None,
            "temporal_check": {
                "passed": False,
                "claim_period": period,
                "evidence_period": None,
                "comparison_period": claim.get("comparison_period"),
                "issues": [],
            },
            "sentence": claim.get("sentence"),
        }

        if claimed_value is None:
            base["reason"] = "No claimed value"
            results.append(base)
            continue
        if not metric_key:
            base["reason"] = "Metric not recognised"
            results.append(base)
            continue
        if not period:
            base["reason"] = "Reporting period not identified for claim"
            base["temporal_check"]["issues"].append("missing period")
            results.append(base)
            continue
        if period.startswith("Q") or str(period).startswith("HY"):
            base["reason"] = (
                f"Claim period {period} is not annual; current official evidence store "
                "is annual-only for this company"
            )
            base["temporal_check"]["issues"].append("non-annual period")
            results.append(base)
            continue

        display_hint = (claim.get("span_in_sentence") or {}).get("text")
        claimed_value, unit = _normalize_money_claim(float(claimed_value), unit)
        base["claimed_value"] = claimed_value
        base["unit"] = unit
        abs_tol = tolerance_for_claim(float(claimed_value), unit, display_hint=display_hint)

        if metric_key in SOURCE_FACT_KEYS:
            if not unit_compatible(unit, "PKR"):
                base["reason"] = f"Unit {unit} incompatible with {metric_key}"
                results.append(base)
                continue
            fact = index.get_fact(entity, metric_key, period)
            if fact is None:
                base["reason"] = f"No official evidence for {metric_key} in {period}"
                results.append(base)
                continue

            expected_pkr = float(fact["value"])
            if unit == "PKR":
                verified = expected_pkr
            else:
                verified = expected_to_claim_unit(expected_pkr, unit, "PKR")

            base["verified_value"] = verified
            base["evidence_ids"] = [fact.get("evidence_id")]
            base["source"] = fact.get("source")
            base["pdf_page"] = fact.get("pdf_page")
            base["temporal_check"]["evidence_period"] = fact.get("period")
            base["temporal_check"]["passed"] = fact.get("period") == period

            if values_agree(float(claimed_value), float(verified), abs_tol):
                base["status"] = STATUS_SUPPORTED
                base["reason"] = (
                    f"Claimed {claimed_value} {unit} agrees with official "
                    f"{metric_key} {verified} within tolerance {abs_tol}"
                )
            else:
                base["status"] = STATUS_CONTRADICTED
                base["reason"] = (
                    f"Claimed {claimed_value} {unit} conflicts with official "
                    f"{metric_key} {verified} ({fact.get('evidence_id')})"
                )
            results.append(base)
            continue

        if metric_key in COMPUTED_METRIC_KEYS:
            expected_kind = (
                "percent"
                if metric_key in {"RevenueGrowth", "GrossProfitMargin", "NetProfitMargin"}
                else "ratio"
            )
            if not unit_compatible(unit, expected_kind):
                base["reason"] = f"Unit {unit} incompatible with {metric_key}"
                results.append(base)
                continue
            payload = index.get_metric(period, metric_key)
            if payload is None:
                base["reason"] = f"No computed official metric {metric_key} for {period}"
                results.append(base)
                continue

            expected_full = float(payload["value"])
            base["verified_value"] = expected_full
            input_ids = list(payload.get("inputs") or [])
            computed_id = f"{entity}-{period}-{metric_key}"
            base["evidence_ids"] = [computed_id, *input_ids]
            src, page = index.supporting_fact_pages(input_ids)
            base["pdf_page"] = page
            base["source"] = f"computed:{src}" if src else "computed"
            base["temporal_check"]["evidence_period"] = period
            base["temporal_check"]["passed"] = True

            if values_agree(float(claimed_value), expected_full, abs_tol):
                base["status"] = STATUS_SUPPORTED
                base["reason"] = (
                    f"Claimed {claimed_value} {unit} agrees with official computed "
                    f"{metric_key} {expected_full:.10g} within tolerance {abs_tol}"
                )
            else:
                rounded = payload.get("rounded")
                if rounded is not None and values_agree(float(claimed_value), float(rounded), 1e-9):
                    base["status"] = STATUS_SUPPORTED
                    base["reason"] = (
                        f"Claimed {claimed_value} {unit} matches rounded official "
                        f"{metric_key} {rounded}"
                    )
                else:
                    base["status"] = STATUS_CONTRADICTED
                    base["reason"] = (
                        f"Claimed {claimed_value} {unit} conflicts with official computed "
                        f"{metric_key} {expected_full:.10g}"
                    )
            results.append(base)
            continue

        base["reason"] = f"Unsupported metric for verification: {metric_key}"
        results.append(base)

    counts = {
        STATUS_SUPPORTED: sum(r["status"] == STATUS_SUPPORTED for r in results),
        STATUS_CONTRADICTED: sum(r["status"] == STATUS_CONTRADICTED for r in results),
        STATUS_UNVERIFIABLE: sum(r["status"] == STATUS_UNVERIFIABLE for r in results),
    }
    return {
        "entity": entity,
        "results": results,
        "summary": {
            "total_claims": len(results),
            "supported": counts[STATUS_SUPPORTED],
            "contradicted": counts[STATUS_CONTRADICTED],
            "unverifiable": counts[STATUS_UNVERIFIABLE],
        },
    }
