"""Independent / limited-independence verification against a reference store."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from run_context import get_context
from rules import (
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
from verify import verify_claims_document


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_reference_path() -> Path:
    return get_context().reference_path


def load_reference(path: Path | None = None) -> dict[str, Any]:
    ref_path = path or default_reference_path()
    if not ref_path.exists():
        raise FileNotFoundError(
            f"Independent reference store not found: {ref_path}. "
            "Run data_ingestion/main.py first."
        )
    return json.loads(ref_path.read_text(encoding="utf-8"))


def reference_as_evidence_stores(reference: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Adapt reference JSON into cleaned-like + metrics-like structures for EvidenceIndex."""
    entity = reference.get("entity")
    ctx = get_context()
    prior, cur_doc, prev_doc = ctx.prev, ctx.cur_doc, ctx.prev_doc
    records: list[dict[str, Any]] = []
    cleaned = {
        "entity": entity,
        "name": reference.get("name"),
        "currency": reference.get("currency"),
        "basis": reference.get("basis"),
        "period_kind": reference.get("period_kind"),
        "records": records,
        "periods": {},
    }
    for period, block in (reference.get("periods") or {}).items():
        fields = {}
        for metric, field in (block.get("fields") or {}).items():
            independence = field.get("independence")
            if independence == "independent_original_filing" or (
                prev_doc and field.get("source") == f"{prev_doc}_original"
            ):
                value_basis = "original"
            elif field.get("role") == "restated_comparative" or (
                prior and period == prior and field.get("source") == cur_doc
            ):
                value_basis = "restated"
            else:
                value_basis = field.get("value_basis")
            payload = {
                "metric": metric,
                "value": field.get("value"),
                "unit": field.get("unit"),
                "evidence_id": field.get("evidence_id"),
                "source": field.get("source"),
                "pdf_page": field.get("pdf_page"),
                "missing": field.get("value") is None,
                "independence": independence,
                "value_basis": value_basis,
                "generation_value": field.get("generation_value"),
                "note": field.get("note"),
            }
            fields[metric] = payload
            records.append(
                {
                    "entity": entity,
                    "period": period,
                    "metric": metric,
                    "value": field.get("value"),
                    "unit": field.get("unit"),
                    "evidence_id": field.get("evidence_id"),
                    "source": field.get("source"),
                    "pdf_page": field.get("pdf_page"),
                    "missing": field.get("value") is None,
                    "independence": independence,
                    "value_basis": value_basis,
                    "generation_value": field.get("generation_value"),
                }
            )
            # Alias generation evidence IDs so computed-metric input checks resolve.
            gen_id = field.get("generation_evidence_id")
            if gen_id and gen_id != field.get("evidence_id"):
                records.append(
                    {
                        "entity": entity,
                        "period": period,
                        "metric": metric,
                        "value": field.get("value"),
                        "unit": field.get("unit"),
                        "evidence_id": gen_id,
                        "source": field.get("source"),
                        "pdf_page": field.get("pdf_page"),
                        "missing": field.get("value") is None,
                        "alias_of": field.get("evidence_id"),
                        "independence": independence,
                        "value_basis": value_basis,
                        "generation_value": field.get("generation_value"),
                    }
                )
        cleaned["periods"][period] = {
            "period": period,
            "period_end": block.get("period_end"),
            "fields": fields,
            "restatement_metadata": block.get("restatement_metadata"),
            "cross_check_vs_AR2024_original": block.get("restatement_metadata"),
        }

    # Ensure computed metrics expose input evidence IDs compatible with aliases
    metrics_by_period = json.loads(json.dumps(reference.get("metrics_by_period") or {}))
    for period, block in metrics_by_period.items():
        for name, payload in (block or {}).items():
            inputs = []
            # Reconstruct inputs from reference field generation/ref ids
            if name == "RevenueGrowth":
                for p, m in ((period, "Revenue"), (prior, "Revenue")):
                    f = ((reference.get("periods") or {}).get(p) or {}).get("fields", {}).get(m) or {}
                    if f.get("generation_evidence_id"):
                        inputs.append(f["generation_evidence_id"])
                    elif f.get("evidence_id"):
                        inputs.append(f["evidence_id"])
            else:
                # margins / ratios: use their formula inputs from same period
                mapping = {
                    "GrossProfitMargin": ["GrossProfit", "Revenue"],
                    "NetProfitMargin": ["NetIncome", "Revenue"],
                    "DebtToEquity": ["TotalLiabilities", "TotalEquity"],
                    "CurrentRatio": ["CurrentAssets", "CurrentLiabilities"],
                }
                for m in mapping.get(name, []):
                    f = ((reference.get("periods") or {}).get(period) or {}).get("fields", {}).get(m) or {}
                    if f.get("generation_evidence_id"):
                        inputs.append(f["generation_evidence_id"])
                    elif f.get("evidence_id"):
                        inputs.append(f["evidence_id"])
            payload["inputs"] = inputs
            payload.setdefault("source", "computed_from_reference")

    metrics = {
        "entity": entity,
        "currency": reference.get("currency"),
        "basis": reference.get("basis"),
        "period_kind": reference.get("period_kind"),
        "metrics_by_period": metrics_by_period,
        "dual_basis_fy2024_ratios": reference.get("dual_basis_fy2024_ratios") or {},
    }
    return cleaned, metrics


def verify_against_independent_reference(
    claims_doc: dict[str, Any],
    *,
    reference: dict[str, Any] | None = None,
    generation_cleaned: dict[str, Any] | None = None,
    generation_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify claims using the independent reference store.

    Labels verification mode:
      - independent: claim period/metric has AR2024-original independence
      - limited_independence: falls back to same-filing family evidence
    """
    reference = reference or load_reference()
    ref_cleaned, ref_metrics = reference_as_evidence_stores(reference)

    # Remap generation evidence IDs (SYS-FY2025-Revenue) to reference IDs
    # (SYS-REF-FY2025-Revenue) so citation checks resolve against the reference store.
    remapped = json.loads(json.dumps(claims_doc))
    id_map = {
        field.get("generation_evidence_id"): field.get("evidence_id")
        for block in (reference.get("periods") or {}).values()
        for field in (block.get("fields") or {}).values()
        if field.get("generation_evidence_id") and field.get("evidence_id")
    }
    # Also map computed generation IDs to synthetic reference computed IDs
    entity = reference.get("entity") or remapped.get("entity") or get_context().ticker
    for claim in remapped.get("claims") or []:
        eid = claim.get("evidence_id")
        metric_key = normalize_metric_key(claim)
        period = claim.get("period")
        if eid and eid in id_map:
            claim["evidence_id"] = id_map[eid]
            claim["generation_evidence_id"] = eid
        elif metric_key in COMPUTED_METRIC_KEYS and period:
            claim["generation_evidence_id"] = eid
            claim["evidence_id"] = f"{entity}-{period}-{metric_key}"
        elif metric_key in SOURCE_FACT_KEYS and period:
            # Fall back to reference fact id even if generation citation missing from map
            ref_field = (
                ((reference.get("periods") or {}).get(period) or {}).get("fields") or {}
            ).get(metric_key)
            if ref_field and ref_field.get("evidence_id"):
                claim["generation_evidence_id"] = eid
                claim["evidence_id"] = ref_field["evidence_id"]

    # Run core verifier against reference evidence
    document = verify_claims_document(remapped, ref_cleaned, ref_metrics)

    independence_map: dict[tuple[str, str], str] = {}
    for period, block in (reference.get("periods") or {}).items():
        for metric, field in (block.get("fields") or {}).items():
            independence_map[(period, metric)] = field.get("independence") or "unknown"

    for row in document["results"]:
        metric_key = row.get("metric_key")
        period = row.get("period")
        # Map computed metrics to underlying independence of inputs when possible
        indep = independence_map.get((period, metric_key))
        if indep is None and metric_key in COMPUTED_METRIC_KEYS:
            # growth uses both years — limited if either side is same-filing
            indep = "limited_independence"
        if indep == "independent_original_filing":
            row["verification_mode"] = "independent"
        else:
            row["verification_mode"] = "limited_independence"
            if row["status"] == STATUS_SUPPORTED:
                row["reason"] = (
                    (row.get("reason") or "")
                    + "; NOTE: limited independence — reference evidence is not fully "
                    "separate from the generation filing family for this claim"
                ).strip("; ")

    # Optional: also compare against generation store to surface closed-loop risk
    closed_loop_note = None
    if generation_cleaned is not None and generation_metrics is not None:
        gen_doc = verify_claims_document(claims_doc, generation_cleaned, generation_metrics)
        closed_loop_note = {
            "generation_summary": gen_doc.get("summary"),
            "warning": (
                "Generation-store verification is closed-loop when the report was produced "
                "from the same cleaned/metrics files. Prefer independent/limited reference results."
            ),
        }

    document["verification_regime"] = {
        "reference_role": reference.get("role"),
        "independence_summary": reference.get("independence_summary"),
        "cross_source_differences": reference.get("cross_source_differences_vs_generation") or [],
        "closed_loop": closed_loop_note,
    }
    document["note"] = (
        "Verification used the independent/reference evidence store. "
        "Claims marked limited_independence are not fully dual-sourced."
    )
    return document
