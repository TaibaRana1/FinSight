"""Build an independent reference evidence store for verification.

Generation evidence (working Mid-2 cleaned JSON) uses AR2025 restated FY2024
comparatives. The independent reference store prefers AR2024 original figures
where restatement differences are documented, enabling cross-source checks that
are not a trivial copy of the generation store.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .pdf_statements import project_root, save_json


def default_raw_path() -> Path:
    return project_root() / "data" / "raw" / "SYS" / "SYS_annual.json"


def default_reference_path() -> Path:
    return project_root() / "data" / "reference" / "SYS_independent_reference.json"


def default_cleaned_path() -> Path:
    return project_root() / "data" / "clean" / "SYS_cleaned.json"


def default_metrics_path() -> Path:
    return project_root() / "data" / "metrics" / "SYS_metrics.json"


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_independent_reference(
    *,
    raw_path: Path | None = None,
    cleaned_path: Path | None = None,
    metrics_path: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    raw = _load(raw_path or default_raw_path())
    cleaned = _load(cleaned_path or default_cleaned_path())
    metrics = _load(metrics_path or default_metrics_path())

    entity = raw.get("entity") or cleaned.get("entity") or "SYS"
    records: list[dict[str, Any]] = []
    periods_out: dict[str, Any] = {}

    for period_key, block in (raw.get("periods") or {}).items():
        fields_out: dict[str, Any] = {}
        restatement = block.get("cross_check_vs_AR2024_original") or {}
        originals = {}
        for section in ("matches", "differences"):
            for metric, payload in (restatement.get(section) or {}).items():
                if "ar2024_original" in payload:
                    originals[metric] = payload

        for metric, field in (block.get("fields") or {}).items():
            # Prefer AR2024 original when available for independent reference.
            if metric in originals:
                value = originals[metric]["ar2024_original"]
                source = "AR2024_original"
                independence = "independent_original_filing"
                note = originals[metric].get("status")
                pdf_page = restatement.get("pl_pdf_page") or restatement.get("sofp_pdf_page")
            else:
                # FY2025 (and unmatched FY2024 lines) — still usable, but not dual-source.
                value = field.get("value")
                source = field.get("source")
                independence = (
                    "same_filing_as_generation"
                    if period_key == "FY2025"
                    else "no_original_override"
                )
                note = "No separate AR2024 original override for this metric."
                pdf_page = field.get("pdf_page")

            evidence_id = f"{entity}-REF-{period_key}-{metric}"
            if independence == "independent_original_filing":
                value_basis = "original"
            elif period_key == "FY2024" and source == "AR2025":
                value_basis = "restated"
            else:
                value_basis = None
            payload = {
                "metric": metric,
                "value": value,
                "unit": field.get("unit") or "PKR",
                "evidence_id": evidence_id,
                "source": source,
                "pdf_page": pdf_page,
                "independence": independence,
                "note": note,
                "value_basis": value_basis,
                "generation_evidence_id": field.get("evidence_id"),
                "generation_value": field.get("value"),
            }
            fields_out[metric] = payload
            records.append(
                {
                    "entity": entity,
                    "period": period_key,
                    "metric": metric,
                    "value": value,
                    "unit": payload["unit"],
                    "evidence_id": evidence_id,
                    "source": source,
                    "pdf_page": pdf_page,
                    "independence": independence,
                    "missing": value is None,
                }
            )

        periods_out[period_key] = {
            "period": period_key,
            "period_end": block.get("period_end"),
            "fields": fields_out,
            "restatement_metadata": restatement or None,
        }

    # Reference metrics recomputed from reference field values (Python only).
    def _val(period: str, metric: str) -> float | None:
        field = ((periods_out.get(period) or {}).get("fields") or {}).get(metric) or {}
        value = field.get("value")
        return None if value is None else float(value)

    def _ratio_payload(
        *,
        name: str,
        period: str,
        value: float,
        unit: str,
        formula: str,
        value_basis: str | None,
        input_values: dict[str, float],
        inputs: list[str],
        source_document: str | None,
    ) -> dict[str, Any]:
        decimals = 2
        return {
            "metric": name,
            "period": period,
            "value": value,
            "rounded": round(value, decimals),
            "unit": unit,
            "formula": formula,
            "inputs": inputs,
            "source": "computed_from_reference",
            "calculation_method": "python_formula",
            "value_basis": value_basis,
            "input_values": input_values,
            "source_document": source_document,
            "available": True,
        }

    def _inputs_for(period: str, names: list[str]) -> list[str]:
        ids = []
        for name in names:
            field = ((periods_out.get(period) or {}).get("fields") or {}).get(name) or {}
            eid = field.get("evidence_id") or field.get("generation_evidence_id")
            if eid:
                ids.append(eid)
        return ids

    metrics_by_period: dict[str, Any] = {}
    for period in periods_out:
        rev = _val(period, "Revenue")
        gp = _val(period, "GrossProfit")
        ni = _val(period, "NetIncome")
        tl = _val(period, "TotalLiabilities")
        te = _val(period, "TotalEquity")
        ca = _val(period, "CurrentAssets")
        cl = _val(period, "CurrentLiabilities")
        # Primary basis: FY2024 reference fields are AR2024 originals; FY2025 is AR2025.
        primary_basis = "original" if period == "FY2024" else None
        primary_doc = "AR2024" if period == "FY2024" else "AR2025"
        block: dict[str, Any] = {}
        if rev and gp is not None:
            raw_m = (gp / rev) * 100.0
            block["GrossProfitMargin"] = _ratio_payload(
                name="GrossProfitMargin",
                period=period,
                value=raw_m,
                unit="percent",
                formula="GrossProfit / Revenue * 100",
                value_basis=primary_basis,
                input_values={"GrossProfit": gp, "Revenue": rev},
                inputs=_inputs_for(period, ["GrossProfit", "Revenue"]),
                source_document=primary_doc,
            )
        if rev and ni is not None:
            raw_m = (ni / rev) * 100.0
            block["NetProfitMargin"] = {
                "metric": "NetProfitMargin",
                "period": period,
                "value": raw_m,
                "rounded": round(raw_m, 2),
                "unit": "percent",
                "formula": "NetIncome / Revenue * 100",
                "inputs": _inputs_for(period, ["NetIncome", "Revenue"]),
                "source": "computed_from_reference",
                "available": True,
            }
        if tl is not None and te:
            raw_m = tl / te
            block["DebtToEquity"] = _ratio_payload(
                name="DebtToEquity",
                period=period,
                value=raw_m,
                unit="ratio",
                formula="TotalLiabilities / TotalEquity",
                value_basis=primary_basis,
                input_values={"TotalLiabilities": tl, "TotalEquity": te},
                inputs=_inputs_for(period, ["TotalLiabilities", "TotalEquity"]),
                source_document=primary_doc,
            )
        if ca is not None and cl:
            raw_m = ca / cl
            block["CurrentRatio"] = _ratio_payload(
                name="CurrentRatio",
                period=period,
                value=raw_m,
                unit="ratio",
                formula="CurrentAssets / CurrentLiabilities",
                value_basis=primary_basis,
                input_values={"CurrentAssets": ca, "CurrentLiabilities": cl},
                inputs=_inputs_for(period, ["CurrentAssets", "CurrentLiabilities"]),
                source_document=primary_doc,
            )
        metrics_by_period[period] = block

    # Dual-basis FY2024 ratios: original from reference values, restated from generation_value.
    fy24_fields = ((periods_out.get("FY2024") or {}).get("fields") or {})
    dual_specs = {
        "GrossProfitMargin": ("GrossProfit", "Revenue", "percent", "GrossProfit / Revenue * 100",
                              lambda a, b: (a / b) * 100.0),
        "DebtToEquity": ("TotalLiabilities", "TotalEquity", "ratio", "TotalLiabilities / TotalEquity",
                         lambda a, b: a / b),
        "CurrentRatio": ("CurrentAssets", "CurrentLiabilities", "ratio", "CurrentAssets / CurrentLiabilities",
                         lambda a, b: a / b),
    }
    dual_fy2024: dict[str, dict[str, Any]] = {"original": {}, "restated": {}}
    for metric_name, (m1, m2, unit, formula, fn) in dual_specs.items():
        f1 = fy24_fields.get(m1) or {}
        f2 = fy24_fields.get(m2) or {}
        orig_pair = (f1.get("value"), f2.get("value"))
        rest_pair = (
            f1.get("generation_value") if f1.get("generation_value") is not None else f1.get("value"),
            f2.get("generation_value") if f2.get("generation_value") is not None else f2.get("value"),
        )
        for basis_name, pair, doc in (
            ("original", orig_pair, "AR2024"),
            ("restated", rest_pair, "AR2025"),
        ):
            a, b = pair
            if a is None or b is None or float(b) == 0:
                dual_fy2024[basis_name][metric_name] = {
                    "metric": metric_name,
                    "period": "FY2024",
                    "value": None,
                    "rounded": None,
                    "unit": unit,
                    "formula": formula,
                    "inputs": [],
                    "source": "computed_from_reference",
                    "value_basis": basis_name,
                    "available": False,
                    "unavailable_reason": f"Missing {basis_name} inputs for {metric_name}",
                }
                continue
            raw_m = float(fn(float(a), float(b)))
            dual_fy2024[basis_name][metric_name] = _ratio_payload(
                name=metric_name,
                period="FY2024",
                value=raw_m,
                unit=unit,
                formula=formula,
                value_basis=basis_name,
                input_values={m1: float(a), m2: float(b)},
                inputs=_inputs_for("FY2024", [m1, m2]),
                source_document=doc,
            )

    for metric_name in dual_specs:
        primary = (metrics_by_period.get("FY2024") or {}).get(metric_name)
        by_basis = {
            "original": dual_fy2024["original"].get(metric_name),
            "restated": dual_fy2024["restated"].get(metric_name),
        }
        if primary is not None:
            primary["by_basis"] = by_basis
            # Keep primary as original (independent reference default).
            orig = by_basis.get("original")
            if orig and orig.get("available") is not False and orig.get("value") is not None:
                primary["value"] = orig["value"]
                primary["rounded"] = orig["rounded"]
                primary["value_basis"] = "original"
                primary["input_values"] = orig.get("input_values")

    rev_2025 = _val("FY2025", "Revenue")
    rev_2024 = _val("FY2024", "Revenue")
    if rev_2025 is not None and rev_2024:
        raw_m = ((rev_2025 - rev_2024) / rev_2024) * 100.0
        metrics_by_period.setdefault("FY2025", {})["RevenueGrowth"] = {
            "metric": "RevenueGrowth",
            "period": "FY2025",
            "value": raw_m,
            "rounded": round(raw_m, 2),
            "unit": "percent",
            "formula": "(FY2025 Revenue - FY2024 Revenue) / FY2024 Revenue * 100",
            "source": "computed_from_reference",
            "available": True,
        }

    # Cross-source diffs vs generation cleaned store
    cross_source: list[dict[str, Any]] = []
    for record in cleaned.get("records") or []:
        period = record.get("period")
        metric = record.get("metric")
        ref = ((periods_out.get(period) or {}).get("fields") or {}).get(metric) or {}
        if not ref or ref.get("value") is None or record.get("value") is None:
            continue
        gen_v = float(record["value"])
        ref_v = float(ref["value"])
        delta = ref_v - gen_v
        if abs(delta) > 0.5:  # PKR absolute
            cross_source.append(
                {
                    "period": period,
                    "metric": metric,
                    "generation_value": gen_v,
                    "reference_value": ref_v,
                    "delta": delta,
                    "status": "restatement_or_source_difference",
                    "independence": ref.get("independence"),
                }
            )

    independent_metric_count = sum(
        1
        for p in periods_out.values()
        for f in (p.get("fields") or {}).values()
        if f.get("independence") == "independent_original_filing"
    )

    document = {
        "entity": entity,
        "name": raw.get("name") or cleaned.get("name"),
        "currency": raw.get("currency") or "PKR",
        "basis": raw.get("basis") or "consolidated",
        "period_kind": "annual",
        "role": "independent_verification_reference",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "independence_summary": {
            "fields_from_ar2024_original": independent_metric_count,
            "total_reference_fields": len(records),
            "limited_independence": independent_metric_count == 0,
            "note": (
                "FY2024 metrics with AR2024 originals are independently sourced relative "
                "to the AR2025-restated generation store. FY2025 still comes from AR2025; "
                "verification against FY2025 is therefore limited-independence and must be "
                "labeled as such."
            ),
        },
        "periods": periods_out,
        "records": records,
        "metrics_by_period": metrics_by_period,
        "dual_basis_fy2024_ratios": dual_fy2024,
        "cross_source_differences_vs_generation": cross_source,
        "generation_store_paths": {
            "cleaned": str(cleaned_path or default_cleaned_path()),
            "metrics": str(metrics_path or default_metrics_path()),
            "raw": str(raw_path or default_raw_path()),
        },
    }

    out = output_path or default_reference_path()
    save_json(document, out)
    document["_output_path"] = str(out)
    return document
