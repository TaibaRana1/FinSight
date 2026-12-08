"""Calculate FinSight financial metrics with plain Python formulas (no LLM)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from clean import default_clean_path, project_root
from run_context import get_context

# Display / benchmark rounding used in the iteration checklist
PCT_DECIMALS = 2
RATIO_DECIMALS = 2

# FY2024 ratios that must be computed independently for original vs restated inputs
DUAL_BASIS_RATIOS = ("GrossProfitMargin", "DebtToEquity", "CurrentRatio")


# Hand-computed SYS reference values from the iteration brief. They apply only to the
# SYS FY2025 reference run; other companies have no external benchmark.
SYS_BENCHMARKS = {
    "FY2025": {
        "RevenueGrowth": 19.15,
        "GrossProfitMargin": 27.88,
        "NetProfitMargin": 13.73,
        "DebtToEquity": 0.55,
        "CurrentRatio": 2.68,
    },
    "FY2024": {
        "GrossProfitMargin": 23.95,
        "NetProfitMargin": 11.06,
        "DebtToEquity": 0.49,
        "CurrentRatio": 2.51,
    },
}

# Extended ratios (computed only when inputs exist; reported, not narrative claims).
EXTENDED_SPECS = {
    "OperatingMargin": ("OperatingProfit", "Revenue", "percent", "OperatingProfit / Revenue * 100"),
    "ReturnOnAssets": ("NetIncome", "TotalAssets", "percent", "NetIncome / TotalAssets * 100"),
    "ReturnOnEquity": ("NetIncome", "TotalEquity", "percent", "NetIncome / TotalEquity * 100"),
}
CORE_FORMULAS = {
    "GrossProfitMargin": (("GrossProfit", "Revenue"), "GrossProfit / Revenue * 100"),
    "NetProfitMargin": (("NetIncome", "Revenue"), "NetIncome / Revenue * 100"),
    "DebtToEquity": (("TotalLiabilities", "TotalEquity"), "TotalLiabilities / TotalEquity"),
    "CurrentRatio": (("CurrentAssets", "CurrentLiabilities"), "CurrentAssets / CurrentLiabilities"),
}


def default_metrics_path() -> Path:
    return get_context().metrics_path


def load_cleaned(path: Path | None = None) -> dict[str, Any]:
    clean_path = path or default_clean_path()
    with clean_path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _value(cleaned: dict[str, Any], period: str, metric: str) -> float | None:
    field = ((cleaned.get("periods") or {}).get(period) or {}).get("fields", {}).get(metric) or {}
    value = field.get("value")
    if value is None:
        return None
    return float(value)


def _evidence(cleaned: dict[str, Any], period: str, metric: str) -> str | None:
    field = ((cleaned.get("periods") or {}).get(period) or {}).get("fields", {}).get(metric) or {}
    return field.get("evidence_id")


def fy2024_basis_field_values(cleaned: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Return original and restated FY2024 source-field values from curated cross-check.

    Does not invent values: only uses cross_check_vs_AR2024_original and, for restated,
    falls back to cleaned working FY2024 fields when already present in cross-check or fields.
    """
    prior = get_context().prev
    block = ((cleaned.get("periods") or {}).get(prior) or {}) if prior else {}
    cross = block.get("cross_check_vs_AR2024_original") or {}
    original: dict[str, float] = {}
    restated: dict[str, float] = {}
    for section in ("matches", "differences"):
        for metric, payload in (cross.get(section) or {}).items():
            if not isinstance(payload, dict):
                continue
            if payload.get("ar2024_original") is not None:
                original[metric] = float(payload["ar2024_original"])
            if payload.get("ar2025_restated") is not None:
                restated[metric] = float(payload["ar2025_restated"])
    # Working cleaned FY2024 fields are the restated comparative set.
    for metric, field in (block.get("fields") or {}).items():
        if field.get("value") is None:
            continue
        if metric not in restated:
            restated[metric] = float(field["value"])
    return {"original": original, "restated": restated}

def revenue_growth(current: float, previous: float) -> float:
    """YoY/period growth in percent. Uses abs(previous) so sign of prior revenue
    does not invert the growth convention. Zero previous is undefined."""
    if previous == 0:
        raise ValueError("revenue growth: division by zero (previous period revenue)")
    return ((current - previous) / abs(previous)) * 100.0


def gross_profit_margin(gross_profit: float, revenue: float) -> float:
    if revenue == 0:
        raise ValueError("gross profit margin: division by zero (revenue)")
    return (gross_profit / revenue) * 100.0


def net_profit_margin(net_income: float, revenue: float) -> float:
    if revenue == 0:
        raise ValueError("net profit margin: division by zero (revenue)")
    return (net_income / revenue) * 100.0


def debt_to_equity(total_liabilities: float, total_equity: float) -> float:
    """Total-liabilities / shareholders' equity (FinSight Mid-2 definition).

    This is NOT interest-bearing-debt / equity. Callers must label the metric
    accordingly when comparing to peer panels that may use borrowings-only debt.
    """
    if total_equity == 0:
        raise ValueError("debt-to-equity: division by zero (total equity)")
    return total_liabilities / total_equity


def current_ratio(current_assets: float, current_liabilities: float) -> float:
    if current_liabilities == 0:
        raise ValueError("current ratio: division by zero (current liabilities)")
    return current_assets / current_liabilities


def _metric_record(
    *,
    name: str,
    period: str,
    value: float,
    unit: str,
    formula: str,
    inputs: list[str],
    rounded: float,
    value_basis: str | None = None,
    input_values: dict[str, float] | None = None,
    source_document: str | None = None,
    unavailable_reason: str | None = None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "metric": name,
        "period": period,
        "value": value,
        "rounded": rounded,
        "unit": unit,
        "formula": formula,
        "inputs": inputs,
        "source": "computed",
        "calculation_method": "python_formula",
    }
    if value_basis is not None:
        record["value_basis"] = value_basis
    if input_values is not None:
        record["input_values"] = input_values
    if source_document is not None:
        record["source_document"] = source_document
    if unavailable_reason is not None:
        record["unavailable_reason"] = unavailable_reason
        record["available"] = False
    else:
        record["available"] = True
    return record


def _unavailable_ratio(
    *,
    name: str,
    period: str,
    unit: str,
    formula: str,
    value_basis: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "metric": name,
        "period": period,
        "value": None,
        "rounded": None,
        "unit": unit,
        "formula": formula,
        "inputs": [],
        "source": "computed",
        "calculation_method": "python_formula",
        "value_basis": value_basis,
        "available": False,
        "unavailable_reason": reason,
    }


def compute_dual_basis_fy2024_ratios(cleaned: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Compute GrossProfitMargin, DebtToEquity, CurrentRatio for original and restated
    prior-period figures (FY2024 for SYS). Empty when the run has no prior period."""
    ctx = get_context()
    prior = ctx.prev
    if not prior:
        return {"original": {}, "restated": {}}
    bases = fy2024_basis_field_values(cleaned)
    out: dict[str, dict[str, Any]] = {"original": {}, "restated": {}}
    specs = {
        "GrossProfitMargin": {
            "unit": "percent",
            "formula": "GrossProfit / Revenue * 100",
            "needed": ("GrossProfit", "Revenue"),
            "compute": lambda vals: gross_profit_margin(vals["GrossProfit"], vals["Revenue"]),
            "decimals": PCT_DECIMALS,
        },
        "DebtToEquity": {
            "unit": "ratio",
            "formula": "TotalLiabilities / TotalEquity",
            "needed": ("TotalLiabilities", "TotalEquity"),
            "compute": lambda vals: debt_to_equity(vals["TotalLiabilities"], vals["TotalEquity"]),
            "decimals": RATIO_DECIMALS,
        },
        "CurrentRatio": {
            "unit": "ratio",
            "formula": "CurrentAssets / CurrentLiabilities",
            "needed": ("CurrentAssets", "CurrentLiabilities"),
            "compute": lambda vals: current_ratio(vals["CurrentAssets"], vals["CurrentLiabilities"]),
            "decimals": RATIO_DECIMALS,
        },
    }
    source_docs = {"original": ctx.prev_doc, "restated": ctx.cur_doc}
    for basis_name, fields in bases.items():
        for metric_name, spec in specs.items():
            missing = [m for m in spec["needed"] if m not in fields or fields[m] is None]
            if missing:
                out[basis_name][metric_name] = _unavailable_ratio(
                    name=metric_name,
                    period=prior,
                    unit=spec["unit"],
                    formula=spec["formula"],
                    value_basis=basis_name,
                    reason=f"Missing {basis_name} inputs: {', '.join(missing)}",
                )
                continue
            vals = {m: float(fields[m]) for m in spec["needed"]}
            if metric_name == "GrossProfitMargin" and vals["Revenue"] == 0:
                out[basis_name][metric_name] = _unavailable_ratio(
                    name=metric_name,
                    period=prior,
                    unit=spec["unit"],
                    formula=spec["formula"],
                    value_basis=basis_name,
                    reason="Revenue is zero; GrossProfitMargin undefined",
                )
                continue
            if metric_name == "DebtToEquity" and vals["TotalEquity"] == 0:
                out[basis_name][metric_name] = _unavailable_ratio(
                    name=metric_name,
                    period=prior,
                    unit=spec["unit"],
                    formula=spec["formula"],
                    value_basis=basis_name,
                    reason="TotalEquity is zero; DebtToEquity undefined",
                )
                continue
            if metric_name == "CurrentRatio" and vals["CurrentLiabilities"] == 0:
                out[basis_name][metric_name] = _unavailable_ratio(
                    name=metric_name,
                    period=prior,
                    unit=spec["unit"],
                    formula=spec["formula"],
                    value_basis=basis_name,
                    reason="CurrentLiabilities is zero; CurrentRatio undefined",
                )
                continue
            raw = float(spec["compute"](vals))
            inputs = [_evidence(cleaned, prior, m) for m in spec["needed"]]
            inputs = [i for i in inputs if i]
            out[basis_name][metric_name] = _metric_record(
                name=metric_name,
                period=prior,
                value=raw,
                unit=spec["unit"],
                formula=spec["formula"],
                inputs=inputs,
                rounded=round(raw, spec["decimals"]),
                value_basis=basis_name,
                input_values=vals,
                source_document=source_docs[basis_name],
            )
    return out


def calculate_metrics(cleaned: dict[str, Any]) -> dict[str, Any]:
    ctx = get_context()
    cur, prior = ctx.cur, ctx.prev
    entity = cleaned.get("entity")
    periods_out: dict[str, Any] = {}
    dual_fy2024 = compute_dual_basis_fy2024_ratios(cleaned)

    for period in ctx.periods:
        is_prior = period == prior
        rev = _value(cleaned, period, "Revenue")
        gp = _value(cleaned, period, "GrossProfit")
        ni = _value(cleaned, period, "NetIncome")
        tl = _value(cleaned, period, "TotalLiabilities")
        te = _value(cleaned, period, "TotalEquity")
        ca = _value(cleaned, period, "CurrentAssets")
        cl = _value(cleaned, period, "CurrentLiabilities")

        metrics: dict[str, Any] = {}

        if rev is not None and gp is not None and rev != 0:
            raw = gross_profit_margin(gp, rev)
            metrics["GrossProfitMargin"] = _metric_record(
                name="GrossProfitMargin",
                period=period,
                value=raw,
                unit="percent",
                formula="GrossProfit / Revenue * 100",
                inputs=[
                    _evidence(cleaned, period, "GrossProfit"),
                    _evidence(cleaned, period, "Revenue"),
                ],
                rounded=round(raw, PCT_DECIMALS),
                value_basis="restated" if is_prior else None,
                input_values={"GrossProfit": gp, "Revenue": rev} if is_prior else None,
                source_document=ctx.cur_doc,
            )

        if rev is not None and ni is not None and rev != 0:
            raw = net_profit_margin(ni, rev)
            metrics["NetProfitMargin"] = _metric_record(
                name="NetProfitMargin",
                period=period,
                value=raw,
                unit="percent",
                formula="NetIncome / Revenue * 100",
                inputs=[
                    _evidence(cleaned, period, "NetIncome"),
                    _evidence(cleaned, period, "Revenue"),
                ],
                rounded=round(raw, PCT_DECIMALS),
            )

        if tl is not None and te is not None and te != 0:
            raw = debt_to_equity(tl, te)
            metrics["DebtToEquity"] = _metric_record(
                name="DebtToEquity",
                period=period,
                value=raw,
                unit="ratio",
                formula="TotalLiabilities / TotalEquity",
                inputs=[
                    _evidence(cleaned, period, "TotalLiabilities"),
                    _evidence(cleaned, period, "TotalEquity"),
                ],
                rounded=round(raw, RATIO_DECIMALS),
                value_basis="restated" if is_prior else None,
                input_values={"TotalLiabilities": tl, "TotalEquity": te} if is_prior else None,
                source_document=ctx.cur_doc,
            )

        if ca is not None and cl is not None and cl != 0:
            raw = current_ratio(ca, cl)
            metrics["CurrentRatio"] = _metric_record(
                name="CurrentRatio",
                period=period,
                value=raw,
                unit="ratio",
                formula="CurrentAssets / CurrentLiabilities",
                inputs=[
                    _evidence(cleaned, period, "CurrentAssets"),
                    _evidence(cleaned, period, "CurrentLiabilities"),
                ],
                rounded=round(raw, RATIO_DECIMALS),
                value_basis="restated" if is_prior else None,
                input_values={"CurrentAssets": ca, "CurrentLiabilities": cl} if is_prior else None,
                source_document=ctx.cur_doc,
            )

        # Attach independently computed original + restated variants for prior-period ratios.
        if is_prior:
            for metric_name in DUAL_BASIS_RATIOS:
                primary = metrics.get(metric_name)
                by_basis = {
                    "original": dual_fy2024.get("original", {}).get(metric_name),
                    "restated": dual_fy2024.get("restated", {}).get(metric_name),
                }
                # Prefer attaching onto existing primary (restated working) record.
                if primary is not None:
                    primary["by_basis"] = by_basis
                    # Ensure primary aligns with restated dual calc when available.
                    restated_variant = by_basis.get("restated")
                    if restated_variant and restated_variant.get("available") is not False:
                        primary["value"] = restated_variant["value"]
                        primary["rounded"] = restated_variant["rounded"]
                        primary["value_basis"] = "restated"
                        primary["input_values"] = restated_variant.get("input_values")
                        primary["formula"] = restated_variant.get("formula") or primary.get("formula")
                elif by_basis.get("restated"):
                    metrics[metric_name] = {
                        **by_basis["restated"],
                        "by_basis": by_basis,
                    }

        periods_out[period] = metrics
    # Growth requires two annual periods — never mix with quarters.
    rev_cur = _value(cleaned, cur, "Revenue")
    rev_prior = _value(cleaned, prior, "Revenue") if prior else None
    if rev_cur is not None and rev_prior is not None and rev_prior != 0:
        raw = revenue_growth(rev_cur, rev_prior)
        periods_out.setdefault(cur, {})["RevenueGrowth"] = _metric_record(
            name="RevenueGrowth",
            period=cur,
            value=raw,
            unit="percent",
            formula=f"({cur} Revenue - {prior} Revenue) / abs({prior} Revenue) * 100",
            inputs=[
                _evidence(cleaned, cur, "Revenue"),
                _evidence(cleaned, prior, "Revenue"),
            ],
            rounded=round(raw, PCT_DECIMALS),
        )

    # Benchmark checks apply only to the SYS reference run.
    benchmarks = SYS_BENCHMARKS if ctx.legacy_sys else {}

    # Allow 0.01 absolute tolerance: hand benchmarks may round 27.8748% to 27.88.
    tolerance = 0.01
    benchmark_results: list[dict[str, Any]] = []
    all_match = True
    for period, expected_map in benchmarks.items():
        for metric_name, expected in expected_map.items():
            got = ((periods_out.get(period) or {}).get(metric_name) or {}).get("rounded")
            match = got is not None and abs(float(got) - float(expected)) <= tolerance
            all_match = all_match and match
            benchmark_results.append(
                {
                    "period": period,
                    "metric": metric_name,
                    "expected": expected,
                    "got": got,
                    "match": match,
                    "tolerance": tolerance,
                }
            )

    headline = {
        name: (periods_out.get(cur) or {}).get(name, {}).get("rounded")
        for name in ("RevenueGrowth", "GrossProfitMargin", "NetProfitMargin",
                     "DebtToEquity", "CurrentRatio")
    }
    result: dict[str, Any] = {
        "entity": entity,
        "name": cleaned.get("name"),
        "currency": cleaned.get("currency"),
        "basis": cleaned.get("basis"),
        "period_kind": "annual",
        "comparison": ctx.comparison,
        "metrics_by_period": periods_out,
        "dual_basis_fy2024_ratios": dual_fy2024,
        # Legacy key name: the current-period headline (FY2025 for SYS).
        "headline_fy2025": headline,
        "benchmarks": {
            "all_match": all_match if benchmarks else None,
            "results": benchmark_results,
        },
    }
    if not benchmarks:
        result["benchmarks"]["note"] = "No external benchmark exists for this company-year."
    result["current_period"] = cur
    result["prior_period"] = prior
    result["extended_metrics_by_period"] = compute_extended_metrics(cleaned, ctx.periods)
    result["metrics_unavailable"] = unavailable_core_metrics(cleaned, ctx.periods, periods_out)
    return result


def _field(cleaned: dict[str, Any], period: str, metric: str) -> dict[str, Any]:
    return ((cleaned.get("periods") or {}).get(period) or {}).get("fields", {}).get(metric) or {}


def _missing_reason(cleaned: dict[str, Any], period: str, metric: str) -> str:
    field = _field(cleaned, period, metric)
    if field.get("value") is not None:
        return ""
    return f"{metric} unavailable ({field.get('missing_reason') or 'not in source data'})"


def compute_extended_metrics(cleaned: dict[str, Any], periods: tuple[str, ...]) -> dict[str, Any]:
    """Operating margin, ROA and ROE where inputs exist. Never imputes a missing input."""
    out: dict[str, Any] = {}
    for period in periods:
        block: dict[str, Any] = {}
        for name, (num, den, unit, formula) in EXTENDED_SPECS.items():
            a, b = _value(cleaned, period, num), _value(cleaned, period, den)
            if a is None or b is None or b == 0:
                reasons = [r for r in (_missing_reason(cleaned, period, num),
                                       _missing_reason(cleaned, period, den)) if r]
                if b == 0:
                    reasons.append(f"{den} is zero")
                block[name] = _unavailable_ratio(name=name, period=period, unit=unit,
                                                 formula=formula, value_basis="reported",
                                                 reason="; ".join(reasons) or "inputs unavailable")
                continue
            raw = (a / b) * 100.0
            inputs = [i for i in (_evidence(cleaned, period, num), _evidence(cleaned, period, den)) if i]
            record = _metric_record(name=name, period=period, value=raw, unit=unit, formula=formula,
                                    inputs=inputs, rounded=round(raw, PCT_DECIMALS),
                                    input_values={num: a, den: b})
            derived = [m for m in (num, den) if _field(cleaned, period, m).get("derived")]
            if derived:
                record["derived_inputs"] = derived
            block[name] = record
        out[period] = block
    return out


def unavailable_core_metrics(cleaned: dict[str, Any], periods: tuple[str, ...],
                             periods_out: dict[str, Any]) -> list[dict[str, Any]]:
    """Core ratios that could not be computed, with the reason (shown in the report)."""
    rows: list[dict[str, Any]] = []
    for period in periods:
        for name, (needed, formula) in CORE_FORMULAS.items():
            if name in (periods_out.get(period) or {}):
                continue
            reasons = [r for r in (_missing_reason(cleaned, period, m) for m in needed) if r]
            rows.append({"period": period, "metric": name, "formula": formula,
                         "reason": "; ".join(reasons) or "denominator is zero"})
    ctx = get_context()
    if "RevenueGrowth" not in (periods_out.get(ctx.cur) or {}):
        if not ctx.prev:
            reason = "no comparative period"
        else:
            reason = "; ".join(r for r in (_missing_reason(cleaned, ctx.cur, "Revenue"),
                                           _missing_reason(cleaned, ctx.prev, "Revenue")) if r)
            reason = reason or "prior revenue is zero"
        rows.append({"period": ctx.cur, "metric": "RevenueGrowth",
                     "formula": "(current Revenue - prior Revenue) / abs(prior Revenue) * 100",
                     "reason": reason})
    return rows


def save_metrics(metrics: dict[str, Any], path: Path | None = None) -> Path:
    out = path or default_metrics_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
        fh.write("\n")
    return out


def run_metrics(clean_path: Path | None = None, metrics_path: Path | None = None) -> dict[str, Any]:
    cleaned = load_cleaned(clean_path)
    metrics = calculate_metrics(cleaned)
    out = save_metrics(metrics, metrics_path)
    metrics["_output_path"] = str(out)
    return metrics


if __name__ == "__main__":
    result = run_metrics()
    print(f"Wrote {result['_output_path']}")
    print("Headline FY2025:")
    for k, v in result["headline_fy2025"].items():
        print(f"  {k}: {v}")
    print(f"Benchmarks match: {result['benchmarks']['all_match']}")
    for row in result["benchmarks"]["results"]:
        status = "OK" if row["match"] else "MISMATCH"
        print(f"  [{status}] {row['period']} {row['metric']}: got {row['got']} expected {row['expected']}")
