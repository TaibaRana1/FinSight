"""Initial verification engine for FinSight claims.

Compares extracted claims against cleaned source facts and independently
computed metrics. Does not invent evidence and does not use an LLM.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rules import (
    COMPUTED_METRIC_KEYS,
    SOURCE_FACT_KEYS,
    STATUS_CONTRADICTED,
    STATUS_SUPPORTED,
    STATUS_UNVERIFIABLE,
    claim_to_canonical,
    expected_to_claim_unit,
    normalize_metric_key,
    parse_evidence_id,
    tolerance_for_claim,
    unit_compatible,
    values_agree,
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_claims_path() -> Path:
    return project_root() / "data" / "claims" / "SYS_FY2025_claims.json"


def default_cleaned_path() -> Path:
    return project_root() / "data" / "clean" / "SYS_cleaned.json"


def default_metrics_path() -> Path:
    return project_root() / "data" / "metrics" / "SYS_metrics.json"


def default_verification_path() -> Path:
    return project_root() / "data" / "verification" / "SYS_FY2025_verification.json"


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


class EvidenceIndex:
    """Lookup index over cleaned facts + computed metrics."""

    def __init__(self, cleaned: dict[str, Any], metrics: dict[str, Any]):
        self.cleaned = cleaned
        self.metrics = metrics
        self.entity = cleaned.get("entity") or metrics.get("entity")
        self.currency = cleaned.get("currency") or metrics.get("currency")
        self.basis = cleaned.get("basis") or metrics.get("basis")
        self.period_kind = cleaned.get("period_kind") or metrics.get("period_kind")

        self.facts_by_id: dict[str, dict[str, Any]] = {}
        self.facts_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
        for record in cleaned.get("records") or []:
            eid = record.get("evidence_id")
            entity = record.get("entity") or self.entity
            metric = record.get("metric")
            period = record.get("period")
            if eid:
                self.facts_by_id[eid] = record
            if entity and metric and period:
                self.facts_by_key[(entity, metric, period)] = record

        self.metrics_by_key: dict[tuple[str, str], dict[str, Any]] = {}
        for period, block in (metrics.get("metrics_by_period") or {}).items():
            if not isinstance(block, dict):
                continue
            for metric_name, payload in block.items():
                self.metrics_by_key[(period, metric_name)] = payload

    def get_fact(self, entity: str | None, metric: str, period: str) -> dict[str, Any] | None:
        ent = entity or self.entity
        if not ent:
            return None
        return self.facts_by_key.get((ent, metric, period))

    def get_fact_by_id(self, evidence_id: str | None) -> dict[str, Any] | None:
        if not evidence_id:
            return None
        return self.facts_by_id.get(evidence_id)

    def get_metric(self, period: str, metric: str) -> dict[str, Any] | None:
        return self.metrics_by_key.get((period, metric))

    def supporting_fact_pages(self, evidence_ids: list[str]) -> tuple[str | None, int | None]:
        """Return first available source + pdf_page from supporting fact IDs."""
        for eid in evidence_ids:
            fact = self.get_fact_by_id(eid)
            if fact:
                return fact.get("source"), fact.get("pdf_page")
        return None, None


def _find_period_mismatch_fact(
    index: EvidenceIndex,
    entity: str | None,
    metric: str,
    claimed_canonical: float,
    abs_tol_canonical: float,
) -> dict[str, Any] | None:
    """If value matches the same metric in a different period, return that fact."""
    for (ent, met, period), fact in index.facts_by_key.items():
        if met != metric:
            continue
        if entity and ent != entity:
            continue
        value = fact.get("value")
        if value is None:
            continue
        if values_agree(claimed_canonical, float(value), abs_tol_canonical):
            return fact
    return None


def _find_period_mismatch_metric(
    index: EvidenceIndex,
    metric: str,
    claimed_display: float,
    abs_tol_display: float,
) -> dict[str, Any] | None:
    for (period, met), payload in index.metrics_by_key.items():
        if met != metric:
            continue
        value = payload.get("value")
        if value is None:
            continue
        if values_agree(claimed_display, float(value), abs_tol_display):
            return {"period": period, "payload": payload, "evidence_id": f"{index.entity}-{period}-{metric}"}
    return None


def verify_claim(
    claim: dict[str, Any],
    index: EvidenceIndex,
    *,
    expected_entity: str | None = None,
) -> dict[str, Any]:
    claim_id = claim.get("claim_id")
    metric_key = normalize_metric_key(claim)
    claimed_value = claim.get("claimed_value")
    unit = claim.get("unit") or ""
    period = claim.get("period")
    comparison_period = claim.get("comparison_period")
    evidence_id = claim.get("evidence_id")
    entity = expected_entity or index.entity

    reasons: list[str] = []
    evidence_ids: list[str] = []
    temporal_check: dict[str, Any] = {
        "passed": False,
        "claim_period": period,
        "evidence_period": None,
        "comparison_period": comparison_period,
        "issues": [],
    }

    result_base = {
        "claim_id": claim_id,
        "metric": claim.get("metric"),
        "metric_key": metric_key,
        "claimed_value": claimed_value,
        "verified_value": None,
        "unit": unit,
        "period": period,
        "comparison_period": comparison_period,
        "status": STATUS_UNVERIFIABLE,
        "reason": "",
        "evidence_ids": evidence_ids,
        "source": None,
        "pdf_page": None,
        "temporal_check": temporal_check,
    }

    # --- structural prerequisites ---
    if claimed_value is None:
        reasons.append("Claim has no claimed_value")
        result_base["reason"] = "; ".join(reasons)
        return result_base
    if not period:
        reasons.append("Claim has no reporting period")
        temporal_check["issues"].append("missing claim period")
        result_base["reason"] = "; ".join(reasons)
        return result_base
    if not metric_key:
        reasons.append("Metric not recognised")
        result_base["reason"] = "; ".join(reasons)
        return result_base

    # company identity from evidence ID if present
    parsed_eid = parse_evidence_id(evidence_id)
    if parsed_eid:
        temporal_check["evidence_period"] = parsed_eid["period"]
        if entity and parsed_eid["entity"] != entity:
            reasons.append(
                f"Evidence entity {parsed_eid['entity']} does not match dataset entity {entity}"
            )
            result_base["reason"] = "; ".join(reasons)
            return result_base
        if parsed_eid["period"] != period:
            temporal_check["issues"].append(
                f"Evidence ID period {parsed_eid['period']} != claim period {period}"
            )
        if parsed_eid["metric"] != metric_key:
            reasons.append(
                f"Evidence ID metric {parsed_eid['metric']} does not match claim metric {metric_key}"
            )

    # currency / basis metadata checks (dataset level)
    if index.currency and index.currency != "PKR" and metric_key in SOURCE_FACT_KEYS:
        reasons.append(f"Unexpected dataset currency {index.currency}")
    if index.basis and str(index.basis).lower() != "consolidated":
        reasons.append(f"Dataset basis is {index.basis}, expected consolidated")
    if index.period_kind and index.period_kind != "annual":
        # do not invent; mark issue if mixing kinds
        temporal_check["issues"].append(f"dataset period_kind={index.period_kind}")

    display_hint = None
    span = claim.get("span_in_sentence") or {}
    if isinstance(span, dict):
        display_hint = span.get("text")
    abs_tol_claim_unit = tolerance_for_claim(
        float(claimed_value), unit, display_hint=display_hint
    )
    claimed_canonical, canonical_kind = claim_to_canonical(float(claimed_value), unit)

    # =========================
    # Source-fact verification
    # =========================
    if metric_key in SOURCE_FACT_KEYS:
        if not unit_compatible(unit, "PKR"):
            reasons.append(f"Unit {unit} incompatible with source-fact metric {metric_key}")
            result_base["reason"] = "; ".join(reasons)
            return result_base

        fact = None
        if evidence_id:
            fact = index.get_fact_by_id(evidence_id)
            if fact is None:
                reasons.append(f"Cited evidence ID not found in cleaned data: {evidence_id}")
                result_base["reason"] = "; ".join(reasons)
                result_base["status"] = STATUS_UNVERIFIABLE
                return result_base
            evidence_ids.append(evidence_id)
        else:
            reasons.append("No evidence ID cited")

        period_fact = index.get_fact(entity, metric_key, period)
        if period_fact is None:
            # try value match in another period
            alt = _find_period_mismatch_fact(
                index,
                entity,
                metric_key,
                claimed_canonical,
                abs_tol_claim_unit * (1_000_000_000.0 if "billion" in unit.lower() else 1.0),
            )
            if alt:
                temporal_check["passed"] = False
                temporal_check["issues"].append(
                    f"No {period} evidence; value matches {alt.get('period')} ({alt.get('evidence_id')})"
                )
                result_base["verified_value"] = expected_to_claim_unit(
                    float(alt["value"]), unit, "PKR"
                )
                result_base["evidence_ids"] = [alt.get("evidence_id")] if alt.get("evidence_id") else []
                result_base["source"] = alt.get("source")
                result_base["pdf_page"] = alt.get("pdf_page")
                result_base["status"] = STATUS_UNVERIFIABLE
                result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                return result_base
            reasons.append(f"No cleaned evidence for {metric_key} in {period}")
            result_base["reason"] = "; ".join(reasons)
            return result_base

        # Prefer period-correct fact as ground truth
        expected_fact = period_fact
        evidence_ids = list(dict.fromkeys([*(evidence_ids), expected_fact.get("evidence_id")]))
        evidence_ids = [e for e in evidence_ids if e]

        # If cited evidence exists but is a different record, flag temporal/evidence issues
        if fact is not None and fact.get("evidence_id") != expected_fact.get("evidence_id"):
            temporal_check["issues"].append(
                f"Cited evidence {evidence_id} differs from period evidence {expected_fact.get('evidence_id')}"
            )
        if fact is not None and fact.get("period") and fact.get("period") != period:
            temporal_check["issues"].append(
                f"Cited evidence belongs to {fact.get('period')}, claim states {period}"
            )

        expected_pkr = float(expected_fact["value"])
        verified_in_claim_unit = expected_to_claim_unit(expected_pkr, unit, "PKR")
        result_base["verified_value"] = verified_in_claim_unit
        result_base["source"] = expected_fact.get("source")
        result_base["pdf_page"] = expected_fact.get("pdf_page")
        result_base["evidence_ids"] = evidence_ids

        # Temporal pass if claim period matches evidence period and no temporal issues from wrong citation period
        evidence_period = expected_fact.get("period")
        temporal_check["evidence_period"] = evidence_period
        temporal_ok = evidence_period == period and not any(
            "belongs to" in issue or "Evidence ID period" in issue for issue in temporal_check["issues"]
        )
        # If evidence ID period mismatches claim, fail temporal even if period_fact is correct
        if parsed_eid and parsed_eid["period"] != period:
            temporal_ok = False
        temporal_check["passed"] = temporal_ok

        # Comparison period existence (informational / soft unless growth-like)
        if comparison_period:
            cmp_fact = index.get_fact(entity, metric_key, comparison_period)
            if cmp_fact is None:
                temporal_check["issues"].append(
                    f"comparison_period {comparison_period} has no {metric_key} evidence"
                )

        if values_agree(float(claimed_value), verified_in_claim_unit, abs_tol_claim_unit):
            if not temporal_ok:
                result_base["status"] = STATUS_UNVERIFIABLE
                reasons.append("Numerical value matches period evidence, but temporal/evidence period check failed")
            else:
                result_base["status"] = STATUS_SUPPORTED
                reasons.append(
                    f"Claimed {claimed_value} {unit} agrees with cleaned {metric_key} "
                    f"{verified_in_claim_unit:.6g} {unit} within tolerance {abs_tol_claim_unit}"
                )
        else:
            result_base["status"] = STATUS_CONTRADICTED
            reasons.append(
                f"NUMERICAL: claimed {claimed_value} {unit}, cleaned evidence "
                f"{verified_in_claim_unit:.6g} {unit} ({expected_fact.get('evidence_id')})"
            )
            # check if value matches another period
            alt = _find_period_mismatch_fact(
                index,
                entity,
                metric_key,
                claimed_canonical,
                abs_tol_claim_unit * (1_000_000_000.0 if "billion" in unit.lower() else 1.0),
            )
            if alt and alt.get("period") != period:
                temporal_check["passed"] = False
                temporal_check["issues"].append(
                    f"Value matches {alt.get('period')} ({alt.get('evidence_id')}), but claim states {period}"
                )

        result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
        return result_base

    # =========================
    # Computed-metric verification
    # =========================
    if metric_key in COMPUTED_METRIC_KEYS:
        expected_kind = "percent" if metric_key in {
            "RevenueGrowth", "GrossProfitMargin", "NetProfitMargin"
        } else "ratio"
        if not unit_compatible(unit, expected_kind):
            reasons.append(f"Unit {unit} incompatible with computed metric {metric_key}")
            result_base["reason"] = "; ".join(reasons)
            return result_base

        metric_payload = index.get_metric(period, metric_key)
        if metric_payload is None:
            alt = _find_period_mismatch_metric(index, metric_key, float(claimed_value), abs_tol_claim_unit)
            if alt:
                temporal_check["passed"] = False
                temporal_check["issues"].append(
                    f"No {period} metric; value matches {alt['period']} ({alt['evidence_id']})"
                )
                result_base["verified_value"] = alt["payload"].get("value")
                result_base["evidence_ids"] = [alt["evidence_id"], *(alt["payload"].get("inputs") or [])]
                result_base["source"] = "computed"
                result_base["status"] = STATUS_UNVERIFIABLE
                result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                return result_base
            reasons.append(f"No computed metric {metric_key} for {period}")
            result_base["reason"] = "; ".join(reasons)
            return result_base

        expected_full = float(metric_payload["value"])
        expected_rounded = metric_payload.get("rounded")
        result_base["verified_value"] = expected_full
        result_base["source"] = "computed"

        input_ids = list(metric_payload.get("inputs") or [])
        computed_id = f"{entity}-{period}-{metric_key}" if entity else evidence_id
        evidence_ids = []
        if evidence_id:
            evidence_ids.append(evidence_id)
        if computed_id and computed_id not in evidence_ids:
            evidence_ids.append(computed_id)
        for iid in input_ids:
            if iid not in evidence_ids:
                evidence_ids.append(iid)
        result_base["evidence_ids"] = evidence_ids

        source, pdf_page = index.supporting_fact_pages(input_ids)
        result_base["source"] = "computed" if source is None else f"computed:{source}"
        result_base["pdf_page"] = pdf_page

        # Evidence ID existence for computed metrics: accepted if metric exists for period
        # and ID period/metric align. Missing cleaned fact ID for the computed ID itself is OK.
        if evidence_id:
            parsed = parse_evidence_id(evidence_id)
            if parsed is None:
                reasons.append(f"Evidence ID format not recognised: {evidence_id}")
            else:
                temporal_check["evidence_period"] = parsed["period"]
                if parsed["period"] != period:
                    temporal_check["issues"].append(
                        f"Evidence ID period {parsed['period']} != claim period {period}"
                    )
                if parsed["metric"] != metric_key:
                    reasons.append(
                        f"Evidence ID metric {parsed['metric']} != claim metric {metric_key}"
                    )
                # Ensure supporting inputs exist
                missing_inputs = [iid for iid in input_ids if index.get_fact_by_id(iid) is None]
                if missing_inputs:
                    reasons.append(f"Supporting evidence missing: {', '.join(missing_inputs)}")
                    result_base["status"] = STATUS_UNVERIFIABLE
                    result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                    return result_base
        else:
            reasons.append("No evidence ID cited")

        temporal_ok = period == (temporal_check.get("evidence_period") or period)
        if temporal_check["issues"]:
            temporal_ok = False
        temporal_check["passed"] = temporal_ok
        temporal_check["evidence_period"] = temporal_check.get("evidence_period") or period

        # Comparison period for growth
        if metric_key == "RevenueGrowth":
            if not comparison_period:
                temporal_check["issues"].append("RevenueGrowth claim missing comparison_period")
            else:
                prior = index.get_fact(entity, "Revenue", comparison_period)
                current = index.get_fact(entity, "Revenue", period)
                if prior is None or current is None:
                    reasons.append("RevenueGrowth supporting revenues unavailable")
                    result_base["status"] = STATUS_UNVERIFIABLE
                    result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                    return result_base
        elif comparison_period:
            # soft check: comparison period should exist for related source facts if any
            pass

        # Compare claimed display value against full-precision expected in claim unit space.
        # Claim units for computed metrics are already percent/ratio.
        if values_agree(float(claimed_value), expected_full, abs_tol_claim_unit):
            if not temporal_ok:
                result_base["status"] = STATUS_UNVERIFIABLE
                reasons.append("Value agrees with computed metric, but temporal/evidence check failed")
            else:
                result_base["status"] = STATUS_SUPPORTED
                reasons.append(
                    f"Claimed {claimed_value} {unit} agrees with computed {metric_key} "
                    f"{expected_full:.10g} (rounded {expected_rounded}) "
                    f"within tolerance {abs_tol_claim_unit}"
                )
        else:
            # Also try agreement with stored rounded value using a tiny epsilon
            if expected_rounded is not None and values_agree(
                float(claimed_value), float(expected_rounded), 1e-9
            ):
                # Rounded matches exactly but full precision outside tol — still Supported
                # if within half-ulp of rounded display convention.
                if not temporal_ok:
                    result_base["status"] = STATUS_UNVERIFIABLE
                    reasons.append("Rounded metric matches, but temporal/evidence check failed")
                else:
                    result_base["status"] = STATUS_SUPPORTED
                    reasons.append(
                        f"Claimed {claimed_value} {unit} matches rounded computed {metric_key} "
                        f"{expected_rounded}; full precision {expected_full:.10g}"
                    )
            else:
                result_base["status"] = STATUS_CONTRADICTED
                reasons.append(
                    f"CALCULATION: claimed {claimed_value} {unit}, computed {metric_key} "
                    f"is {expected_full:.10g} {unit}"
                )
                alt = _find_period_mismatch_metric(
                    index, metric_key, float(claimed_value), abs_tol_claim_unit
                )
                if alt and alt["period"] != period:
                    temporal_check["passed"] = False
                    temporal_check["issues"].append(
                        f"Value matches {alt['period']} ({alt['evidence_id']}), but claim states {period}"
                    )

        result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
        return result_base

    reasons.append(f"Unsupported metric key for verification: {metric_key}")
    result_base["reason"] = "; ".join(reasons)
    return result_base


def verify_claims_document(
    claims_doc: dict[str, Any],
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
) -> dict[str, Any]:
    index = EvidenceIndex(cleaned, metrics)
    claims = claims_doc.get("claims") or []
    results = [
        verify_claim(claim, index, expected_entity=claims_doc.get("entity") or index.entity)
        for claim in claims
    ]

    counts = {
        STATUS_SUPPORTED: sum(r["status"] == STATUS_SUPPORTED for r in results),
        STATUS_CONTRADICTED: sum(r["status"] == STATUS_CONTRADICTED for r in results),
        STATUS_UNVERIFIABLE: sum(r["status"] == STATUS_UNVERIFIABLE for r in results),
    }
    return {
        "entity": claims_doc.get("entity") or index.entity,
        "source_claims": None,
        "currency": index.currency,
        "basis": index.basis,
        "period_kind": index.period_kind,
        "results": results,
        "summary": {
            "total_claims": len(results),
            "supported": counts[STATUS_SUPPORTED],
            "contradicted": counts[STATUS_CONTRADICTED],
            "unverifiable": counts[STATUS_UNVERIFIABLE],
            "temporal_flags": sum(not r["temporal_check"]["passed"] for r in results if r["temporal_check"]["issues"]),
        },
        "note": (
            "Initial verification compares extracted claims to cleaned source facts and "
            "independently computed metrics. No LLM was used for numerical checks."
        ),
    }


def save_verification(document: dict[str, Any], path: Path | None = None) -> Path:
    out = path or default_verification_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(document, fh, indent=2)
        fh.write("\n")
    return out


def run_verification(
    claims_path: Path | None = None,
    cleaned_path: Path | None = None,
    metrics_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    claims_file = claims_path or default_claims_path()
    cleaned_file = cleaned_path or default_cleaned_path()
    metrics_file = metrics_path or default_metrics_path()

    claims_doc = load_json(claims_file)
    cleaned = load_json(cleaned_file)
    metrics = load_json(metrics_file)

    document = verify_claims_document(claims_doc, cleaned, metrics)
    document["source_claims"] = str(claims_file)
    document["source_cleaned"] = str(cleaned_file)
    document["source_metrics"] = str(metrics_file)

    out = save_verification(document, output_path)
    document["_output_path"] = str(out)
    return document
