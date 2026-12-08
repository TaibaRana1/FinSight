"""Initial verification engine for FinSight claims.

Compares extracted claims against cleaned source facts and independently
computed metrics. Does not invent evidence and does not use an LLM.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import sys as _sys

_FFI_ROOT = str(Path(__file__).resolve().parents[1])
if _FFI_ROOT not in _sys.path:
    _sys.path.insert(0, _FFI_ROOT)

from run_context import get_context  # noqa: E402
from rules import (  # noqa: E402
    COMPUTED_METRIC_KEYS,
    SOURCE_FACT_KEYS,
    STATUS_CONTRADICTED,
    STATUS_SUPPORTED,
    STATUS_UNVERIFIABLE,
    VALUE_BASIS_ORIGINAL,
    VALUE_BASIS_RESTATED,
    claim_to_canonical,
    expected_to_claim_unit,
    infer_value_basis_from_fact,
    normalize_metric_key,
    normalize_value_basis,
    parse_evidence_id,
    tolerance_for_claim,
    unit_compatible,
    values_agree,
)


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_claims_path() -> Path:
    return get_context().claims_path


def default_cleaned_path() -> Path:
    return get_context().clean_path


def default_metrics_path() -> Path:
    return get_context().metrics_path


def default_verification_path() -> Path:
    return get_context().verification_path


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
        # (entity, metric, period, value_basis) -> numeric value
        self.basis_values: dict[tuple[str, str, str, str], float] = {}
        # metrics where original and restated FY values disagree
        self.restatement_diff_metrics: set[tuple[str, str]] = set()

        for record in cleaned.get("records") or []:
            eid = record.get("evidence_id")
            entity = record.get("entity") or self.entity
            metric = record.get("metric")
            period = record.get("period")
            enriched = dict(record)
            if enriched.get("value_basis") is None:
                inferred = infer_value_basis_from_fact(enriched)
                if inferred:
                    enriched["value_basis"] = inferred
            if eid:
                self.facts_by_id[eid] = enriched
            if entity and metric and period:
                self.facts_by_key[(entity, metric, period)] = enriched
                vb = normalize_value_basis(enriched.get("value_basis"))
                if vb and enriched.get("value") is not None:
                    self.basis_values[(entity, metric, period, vb)] = float(enriched["value"])

        # Index both original and restated values from cross-check metadata.
        for period, block in (cleaned.get("periods") or {}).items():
            cross = block.get("cross_check_vs_AR2024_original") or {}
            for section in ("matches", "differences"):
                for metric, payload in (cross.get(section) or {}).items():
                    if not isinstance(payload, dict):
                        continue
                    orig = payload.get("ar2024_original")
                    rest = payload.get("ar2025_restated")
                    ent = self.entity
                    if ent and orig is not None:
                        self.basis_values[(ent, metric, period, VALUE_BASIS_ORIGINAL)] = float(orig)
                    if ent and rest is not None:
                        self.basis_values[(ent, metric, period, VALUE_BASIS_RESTATED)] = float(rest)
                    if (
                        section == "differences"
                        and ent
                        and orig is not None
                        and rest is not None
                        and abs(float(orig) - float(rest)) > 0.5
                    ):
                        self.restatement_diff_metrics.add((period, metric))

            # Reference-store fields may expose generation_value alongside original.
            for metric, field in (block.get("fields") or {}).items():
                ent = self.entity
                if not ent:
                    continue
                vb = normalize_value_basis(
                    field.get("value_basis")
                    or infer_value_basis_from_fact(field)
                )
                if vb and field.get("value") is not None:
                    self.basis_values[(ent, metric, period, vb)] = float(field["value"])
                gen_v = field.get("generation_value")
                if gen_v is not None and vb == VALUE_BASIS_ORIGINAL:
                    self.basis_values[(ent, metric, period, VALUE_BASIS_RESTATED)] = float(gen_v)
                    if abs(float(gen_v) - float(field["value"])) > 0.5:
                        self.restatement_diff_metrics.add((period, metric))
                elif gen_v is not None and vb == VALUE_BASIS_RESTATED:
                    # generation is restated; original may already be indexed via cross_check
                    pass

        self.metrics_by_key: dict[tuple[str, str], dict[str, Any]] = {}
        # (period, metric, value_basis) -> metric payload for dual-basis ratios
        self.metrics_by_basis: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.dual_basis_ratio_diff: set[tuple[str, str]] = set()

        for period, block in (metrics.get("metrics_by_period") or {}).items():
            if not isinstance(block, dict):
                continue
            for metric_name, payload in block.items():
                self.metrics_by_key[(period, metric_name)] = payload
                by_basis = payload.get("by_basis") if isinstance(payload, dict) else None
                if isinstance(by_basis, dict):
                    values_for_diff = []
                    for basis_name, variant in by_basis.items():
                        if not isinstance(variant, dict):
                            continue
                        nb = normalize_value_basis(basis_name) or normalize_value_basis(
                            variant.get("value_basis")
                        )
                        if not nb:
                            continue
                        self.metrics_by_basis[(period, metric_name, nb)] = variant
                        if variant.get("available") is not False and variant.get("value") is not None:
                            values_for_diff.append(float(variant["value"]))
                    if len(values_for_diff) >= 2 and abs(values_for_diff[0] - values_for_diff[1]) > 1e-9:
                        self.dual_basis_ratio_diff.add((period, metric_name))
                else:
                    vb = normalize_value_basis(
                        (payload or {}).get("value_basis") if isinstance(payload, dict) else None
                    )
                    if vb and isinstance(payload, dict):
                        self.metrics_by_basis[(period, metric_name, vb)] = payload

        # Also index top-level dual-basis prior-period ratios if present
        # (legacy key name dual_basis_fy2024_ratios; each variant carries its own period).
        prior_period = get_context().prev
        for basis_name, block in (metrics.get("dual_basis_fy2024_ratios") or {}).items():
            nb = normalize_value_basis(basis_name)
            if not nb or not isinstance(block, dict):
                continue
            for metric_name, variant in block.items():
                if isinstance(variant, dict):
                    variant_period = variant.get("period") or prior_period
                    if variant_period:
                        self.metrics_by_basis.setdefault((variant_period, metric_name, nb), variant)

    def get_fact(self, entity: str | None, metric: str, period: str) -> dict[str, Any] | None:
        ent = entity or self.entity
        if not ent:
            return None
        return self.facts_by_key.get((ent, metric, period))

    def get_fact_by_id(self, evidence_id: str | None) -> dict[str, Any] | None:
        if not evidence_id:
            return None
        return self.facts_by_id.get(evidence_id)

    def get_metric(
        self, period: str, metric: str, value_basis: str | None = None
    ) -> dict[str, Any] | None:
        if value_basis:
            nb = normalize_value_basis(value_basis)
            if nb:
                variant = self.metrics_by_basis.get((period, metric, nb))
                if variant is not None:
                    return variant
        return self.metrics_by_key.get((period, metric))

    def get_basis_value(
        self, entity: str | None, metric: str, period: str, value_basis: str
    ) -> float | None:
        ent = entity or self.entity
        if not ent:
            return None
        return self.basis_values.get((ent, metric, period, value_basis))

    def basis_is_ambiguous(self, period: str | None, metric: str | None) -> bool:
        if not period or not metric:
            return False
        if (period, metric) in self.restatement_diff_metrics:
            return True
        return (period, metric) in self.dual_basis_ratio_diff

    def ratio_basis_is_ambiguous(self, period: str | None, metric: str | None) -> bool:
        if not period or not metric:
            return False
        return (period, metric) in self.dual_basis_ratio_diff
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


def _resolve_claim_value_basis(claim: dict[str, Any]) -> str | None:
    for key in ("value_basis", "financial_basis", "restatement_basis"):
        basis = normalize_value_basis(claim.get(key))
        if basis:
            return basis
    return None


def _metric_mismatch_outcome(
    *,
    claim_metric: str,
    evidence_metric: str,
    claimed_value: float,
    unit: str,
    abs_tol: float,
    index: EvidenceIndex,
    evidence_id: str | None,
    period: str | None,
    entity: str | None,
) -> tuple[str, str, float | None]:
    """Never returns Supported. Contradicted when cited evidence value clearly matches the claim number."""
    reason = (
        f"Evidence ID metric {evidence_metric} does not match claim metric {claim_metric}"
    )
    cited_value = None
    if evidence_metric in SOURCE_FACT_KEYS:
        fact = index.get_fact_by_id(evidence_id) if evidence_id else None
        if fact is None and period:
            fact = index.get_fact(entity, evidence_metric, period)
        if fact and fact.get("value") is not None:
            cited_value = expected_to_claim_unit(float(fact["value"]), unit, "PKR")
    elif evidence_metric in COMPUTED_METRIC_KEYS and period:
        payload = index.get_metric(period, evidence_metric)
        if payload and payload.get("value") is not None:
            cited_value = float(payload["value"])

    if cited_value is not None and unit_compatible(
        unit, "PKR" if evidence_metric in SOURCE_FACT_KEYS else (
            "percent" if evidence_metric in {"RevenueGrowth", "GrossProfitMargin", "NetProfitMargin", "NetProfitGrowth"}
            else "ratio"
        )
    ):
        if values_agree(float(claimed_value), float(cited_value), abs_tol):
            return (
                STATUS_CONTRADICTED,
                reason
                + f"; cited {evidence_metric} value {cited_value} matches claimed number under wrong metric label",
                cited_value,
            )
    return (
        STATUS_UNVERIFIABLE,
        reason + "; cannot Support a claim from evidence for a different metric",
        cited_value,
    )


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
    claim_value_basis = _resolve_claim_value_basis(claim)

    reasons: list[str] = []
    evidence_ids: list[str] = []
    temporal_check: dict[str, Any] = {
        "passed": False,
        "claim_period": period,
        "evidence_period": None,
        "comparison_period": comparison_period,
        "issues": [],
    }
    provenance_check: dict[str, Any] = {
        "claim_value_basis": claim_value_basis,
        "evidence_value_basis": None,
        "passed": False,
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
        "value_basis": claim_value_basis,
        "source_filing": claim.get("source_filing"),
        "status": STATUS_UNVERIFIABLE,
        "reason": "",
        "evidence_ids": evidence_ids,
        "source": None,
        "pdf_page": None,
        "temporal_check": temporal_check,
        "provenance_check": provenance_check,
    }

    # --- qualitative / non-numeric claims ---
    claim_category = claim.get("claim_category")
    if claimed_value is None:
        reasons.append(
            "Non-numeric/qualitative claim cannot be numerically verified against the Mid-2 evidence store"
            if claim_category
            else "Claim has no claimed_value"
        )
        result_base["reason"] = "; ".join(reasons)
        result_base["status"] = STATUS_UNVERIFIABLE
        result_base["claim_category"] = claim_category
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

    display_hint = None
    span = claim.get("span_in_sentence") or {}
    if isinstance(span, dict):
        display_hint = span.get("text")
    abs_tol_claim_unit = tolerance_for_claim(
        float(claimed_value), unit, display_hint=display_hint
    )
    claimed_canonical, canonical_kind = claim_to_canonical(float(claimed_value), unit)

    # company identity + hard metric match from evidence ID if present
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
            status, mismatch_reason, cited_val = _metric_mismatch_outcome(
                claim_metric=metric_key,
                evidence_metric=parsed_eid["metric"],
                claimed_value=float(claimed_value),
                unit=unit,
                abs_tol=abs_tol_claim_unit,
                index=index,
                evidence_id=evidence_id,
                period=period,
                entity=entity,
            )
            reasons.append(mismatch_reason)
            if cited_val is not None:
                result_base["verified_value"] = cited_val
            if evidence_id:
                result_base["evidence_ids"] = [evidence_id]
            result_base["status"] = status
            result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
            temporal_check["passed"] = False
            return result_base

    # currency / consolidation metadata checks (dataset level)
    if index.currency and index.currency != "PKR" and metric_key in SOURCE_FACT_KEYS:
        reasons.append(f"Unexpected dataset currency {index.currency}")
    expected_basis = str(get_context().basis or "consolidated").lower()
    if index.basis and str(index.basis).lower() != expected_basis:
        reasons.append(f"Dataset basis is {index.basis}, expected {expected_basis}")
    if index.period_kind and index.period_kind != "annual":
        temporal_check["issues"].append(f"dataset period_kind={index.period_kind}")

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
            # Fact record metric must also align when present
            if fact.get("metric") and fact.get("metric") != metric_key:
                status, mismatch_reason, cited_val = _metric_mismatch_outcome(
                    claim_metric=metric_key,
                    evidence_metric=str(fact.get("metric")),
                    claimed_value=float(claimed_value),
                    unit=unit,
                    abs_tol=abs_tol_claim_unit,
                    index=index,
                    evidence_id=evidence_id,
                    period=period,
                    entity=entity,
                )
                reasons.append(mismatch_reason)
                result_base["verified_value"] = cited_val
                result_base["evidence_ids"] = evidence_ids
                result_base["status"] = status
                result_base["reason"] = "; ".join(reasons)
                return result_base
        else:
            reasons.append("No evidence ID cited")

        period_fact = index.get_fact(entity, metric_key, period)
        if period_fact is None and claim_value_basis:
            # Allow basis-only lookup when primary period fact missing
            basis_val = index.get_basis_value(entity, metric_key, period, claim_value_basis)
            if basis_val is not None:
                period_fact = {
                    "metric": metric_key,
                    "period": period,
                    "value": basis_val,
                    "unit": "PKR",
                    "evidence_id": evidence_id,
                    "value_basis": claim_value_basis,
                    "source": (
                        get_context().prev_doc
                        if claim_value_basis == VALUE_BASIS_ORIGINAL
                        else get_context().cur_doc
                    ),
                }

        if period_fact is None:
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

        expected_fact = dict(period_fact)
        evidence_basis = infer_value_basis_from_fact(expected_fact)
        provenance_check["evidence_value_basis"] = evidence_basis

        # Ambiguous / mismatched original vs restated provenance
        if claim_value_basis is None and index.basis_is_ambiguous(period, metric_key):
            provenance_check["issues"].append(
                f"Claim missing value_basis while {period} {metric_key} has distinct "
                f"original vs restated values"
            )
            reasons.append(provenance_check["issues"][-1])
            result_base["status"] = STATUS_UNVERIFIABLE
            result_base["verified_value"] = expected_to_claim_unit(
                float(expected_fact["value"]), unit, "PKR"
            )
            result_base["evidence_ids"] = list(
                dict.fromkeys([*(evidence_ids), expected_fact.get("evidence_id")])
            )
            result_base["source"] = expected_fact.get("source")
            result_base["pdf_page"] = expected_fact.get("pdf_page")
            result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
            return result_base

        if claim_value_basis is not None:
            basis_expected = index.get_basis_value(entity, metric_key, period, claim_value_basis)
            if basis_expected is None and evidence_basis == claim_value_basis:
                basis_expected = float(expected_fact["value"])
            if basis_expected is None:
                provenance_check["issues"].append(
                    f"No {claim_value_basis} evidence available for {period} {metric_key}"
                )
                reasons.append(provenance_check["issues"][-1])
                result_base["status"] = STATUS_UNVERIFIABLE
                result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                return result_base
            if evidence_basis and evidence_basis != claim_value_basis:
                # Store primary fact is the other basis; switch comparison to claim basis values.
                reasons.append(
                    f"Claim value_basis={claim_value_basis} differs from store primary "
                    f"basis={evidence_basis}; verifying against {claim_value_basis} values"
                )
            expected_fact = dict(expected_fact)
            expected_fact["value"] = basis_expected
            expected_fact["value_basis"] = claim_value_basis
            evidence_basis = claim_value_basis
            provenance_check["evidence_value_basis"] = evidence_basis

        provenance_check["passed"] = not provenance_check["issues"] and (
            claim_value_basis is None
            or evidence_basis is None
            or claim_value_basis == evidence_basis
        )
        if claim_value_basis and evidence_basis and claim_value_basis != evidence_basis:
            provenance_check["passed"] = False
            provenance_check["issues"].append(
                f"Basis mismatch: claim={claim_value_basis}, evidence={evidence_basis}"
            )
            reasons.append(provenance_check["issues"][-1])
            result_base["status"] = STATUS_UNVERIFIABLE
            result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
            return result_base

        evidence_ids = list(dict.fromkeys([*(evidence_ids), expected_fact.get("evidence_id")]))
        evidence_ids = [e for e in evidence_ids if e]

        if fact is not None and fact.get("evidence_id") != expected_fact.get("evidence_id"):
            # Same metric/period alternate id is OK; different metric already rejected
            if fact.get("metric") == metric_key and fact.get("period") == period:
                pass
            else:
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
        result_base["value_basis"] = claim_value_basis or evidence_basis

        evidence_period = expected_fact.get("period") or period
        temporal_check["evidence_period"] = evidence_period
        temporal_ok = evidence_period == period and not any(
            "belongs to" in issue or "Evidence ID period" in issue for issue in temporal_check["issues"]
        )
        if parsed_eid and parsed_eid["period"] != period:
            temporal_ok = False
        temporal_check["passed"] = temporal_ok

        if comparison_period:
            cmp_fact = index.get_fact(entity, metric_key, comparison_period)
            if cmp_fact is None:
                temporal_check["issues"].append(
                    f"comparison_period {comparison_period} has no {metric_key} evidence"
                )

        if values_agree(float(claimed_value), verified_in_claim_unit, abs_tol_claim_unit):
            if not temporal_ok or not provenance_check["passed"]:
                result_base["status"] = STATUS_UNVERIFIABLE
                if not temporal_ok:
                    reasons.append(
                        "Numerical value matches period evidence, but temporal/evidence period check failed"
                    )
                if not provenance_check["passed"]:
                    reasons.append("Provenance/basis check failed")
            else:
                result_base["status"] = STATUS_SUPPORTED
                basis_note = f" [{claim_value_basis or evidence_basis}]" if (claim_value_basis or evidence_basis) else ""
                reasons.append(
                    f"Claimed {claimed_value} {unit} agrees with cleaned {metric_key}{basis_note} "
                    f"{verified_in_claim_unit:.6g} {unit} within tolerance {abs_tol_claim_unit}"
                )
        else:
            result_base["status"] = STATUS_CONTRADICTED
            reasons.append(
                f"NUMERICAL: claimed {claimed_value} {unit}, cleaned evidence "
                f"{verified_in_claim_unit:.6g} {unit} ({expected_fact.get('evidence_id')})"
            )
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

        result_base["reason"] = "; ".join(reasons + temporal_check["issues"] + provenance_check["issues"])
        return result_base

    # =========================
    # Computed-metric verification
    # =========================
    if metric_key in COMPUTED_METRIC_KEYS:
        expected_kind = "percent" if metric_key in {
            "RevenueGrowth", "GrossProfitMargin", "NetProfitMargin", "NetProfitGrowth"
        } else "ratio"
        if not unit_compatible(unit, expected_kind):
            reasons.append(f"Unit {unit} incompatible with computed metric {metric_key}")
            result_base["reason"] = "; ".join(reasons)
            return result_base

        # Dual-basis prior-period ratios: require matching value_basis; never guess.
        dual_ratio = (
            metric_key in {"GrossProfitMargin", "DebtToEquity", "CurrentRatio"}
            # NetProfitMargin is dual-basis only when the reference provides both variants.
            or (metric_key == "NetProfitMargin"
                and (period, metric_key) in index.dual_basis_ratio_diff)
        ) and get_context().prev is not None and period == get_context().prev

        # Revenue growth whose prior-year revenue differs between the original prior-year
        # filing and the current filing's comparative column: the claim cannot be confirmed
        # without knowing its basis. Never guess (Unverifiable, both values reported).
        growth_basis_sensitive = (
            metric_key == "RevenueGrowth"
            and claim_value_basis is None
            and period == get_context().cur
            and index.ratio_basis_is_ambiguous(period, metric_key)
        )
        if growth_basis_sensitive:
            variants = {
                nb: index.metrics_by_basis.get((period, metric_key, nb))
                for nb in (VALUE_BASIS_ORIGINAL, VALUE_BASIS_RESTATED)
            }
            shown = ", ".join(
                f"{nb} basis {float(v['value']):.2f}%"
                for nb, v in variants.items()
                if v and v.get("value") is not None
            )
            provenance_check["issues"].append(
                f"{period} {metric_key} depends on prior-year revenue that differs between "
                f"filings ({shown}); claim does not state its basis"
            )
            reasons.append(provenance_check["issues"][-1])
            primary = index.get_metric(period, metric_key)
            if primary and primary.get("value") is not None:
                result_base["verified_value"] = primary.get("value")
            result_base["status"] = STATUS_UNVERIFIABLE
            result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
            return result_base

        if dual_ratio and claim_value_basis is None and index.ratio_basis_is_ambiguous(period, metric_key):
            provenance_check["issues"].append(
                f"Claim missing value_basis while {period} {metric_key} has distinct "
                f"original vs restated computed ratios"
            )
            reasons.append(provenance_check["issues"][-1])
            primary = index.get_metric(period, metric_key)
            if primary and primary.get("value") is not None:
                result_base["verified_value"] = primary.get("value")
            result_base["status"] = STATUS_UNVERIFIABLE
            result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
            return result_base

        metric_payload = index.get_metric(period, metric_key, claim_value_basis)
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

        if metric_payload.get("available") is False or metric_payload.get("value") is None:
            reasons.append(
                metric_payload.get("unavailable_reason")
                or f"Computed {metric_key} unavailable for requested basis"
            )
            result_base["status"] = STATUS_UNVERIFIABLE
            result_base["reason"] = "; ".join(reasons)
            return result_base

        evidence_basis = normalize_value_basis(metric_payload.get("value_basis"))
        provenance_check["evidence_value_basis"] = evidence_basis

        if dual_ratio and claim_value_basis and evidence_basis and claim_value_basis != evidence_basis:
            # Try explicit opposite/other basis lookup before failing.
            remapped = index.get_metric(period, metric_key, claim_value_basis)
            if (
                remapped
                and remapped.get("available") is not False
                and remapped.get("value") is not None
                and normalize_value_basis(remapped.get("value_basis")) == claim_value_basis
            ):
                metric_payload = remapped
                evidence_basis = claim_value_basis
                provenance_check["evidence_value_basis"] = evidence_basis
            else:
                provenance_check["issues"].append(
                    f"Basis mismatch: claim={claim_value_basis}, evidence={evidence_basis}"
                )
                reasons.append(provenance_check["issues"][-1])
                result_base["verified_value"] = metric_payload.get("value")
                result_base["status"] = STATUS_UNVERIFIABLE
                result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                return result_base

        if dual_ratio and claim_value_basis and evidence_basis is None:
            # Payload selected by basis key but variant omitted value_basis label — trust lookup key.
            evidence_basis = claim_value_basis
            provenance_check["evidence_value_basis"] = evidence_basis

        provenance_check["passed"] = not provenance_check["issues"] and (
            not dual_ratio
            or claim_value_basis is None
            or evidence_basis is None
            or claim_value_basis == evidence_basis
        )

        expected_full = float(metric_payload["value"])
        expected_rounded = metric_payload.get("rounded")
        result_base["verified_value"] = expected_full
        result_base["source"] = "computed"
        result_base["value_basis"] = claim_value_basis or evidence_basis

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
                    # Hard fail: never Support wrong-metric evidence (already handled early;
                    # keep as Unverifiable if this path is reached).
                    status, mismatch_reason, cited_val = _metric_mismatch_outcome(
                        claim_metric=metric_key,
                        evidence_metric=parsed["metric"],
                        claimed_value=float(claimed_value),
                        unit=unit,
                        abs_tol=abs_tol_claim_unit,
                        index=index,
                        evidence_id=evidence_id,
                        period=period,
                        entity=entity,
                    )
                    reasons.append(mismatch_reason)
                    result_base["verified_value"] = cited_val
                    result_base["status"] = status
                    result_base["reason"] = "; ".join(reasons + temporal_check["issues"])
                    return result_base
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

        if values_agree(float(claimed_value), expected_full, abs_tol_claim_unit):
            if not temporal_ok or not provenance_check["passed"]:
                result_base["status"] = STATUS_UNVERIFIABLE
                if not temporal_ok:
                    reasons.append(
                        "Value agrees with computed metric, but temporal/evidence check failed"
                    )
                if not provenance_check["passed"]:
                    reasons.append("Provenance/basis check failed for computed ratio")
            else:
                result_base["status"] = STATUS_SUPPORTED
                basis_note = (
                    f" [{claim_value_basis or evidence_basis}]"
                    if (claim_value_basis or evidence_basis)
                    else ""
                )
                reasons.append(
                    f"Claimed {claimed_value} {unit} agrees with computed {metric_key}{basis_note} "
                    f"{expected_full:.10g} (rounded {expected_rounded}) "
                    f"within tolerance {abs_tol_claim_unit}"
                )
        else:
            if expected_rounded is not None and values_agree(
                float(claimed_value), float(expected_rounded), 1e-9
            ):
                if not temporal_ok or not provenance_check["passed"]:
                    result_base["status"] = STATUS_UNVERIFIABLE
                    reasons.append("Rounded metric matches, but temporal/provenance check failed")
                else:
                    result_base["status"] = STATUS_SUPPORTED
                    reasons.append(
                        f"Claimed {claimed_value} {unit} matches rounded computed {metric_key} "
                        f"{expected_rounded}; full precision {expected_full:.10g}"
                    )
            else:
                result_base["status"] = STATUS_CONTRADICTED
                basis_note = (
                    f" [{claim_value_basis or evidence_basis}]"
                    if (claim_value_basis or evidence_basis)
                    else ""
                )
                reasons.append(
                    f"CALCULATION: claimed {claimed_value} {unit}, computed {metric_key}{basis_note} "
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

        result_base["reason"] = "; ".join(
            reasons + temporal_check["issues"] + provenance_check["issues"]
        )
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
