"""Calculate FinSight financial metrics with plain Python formulas (no LLM)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from clean import default_clean_path, project_root

# Display / benchmark rounding used in the iteration checklist
PCT_DECIMALS = 2
RATIO_DECIMALS = 2


def default_metrics_path() -> Path:
    return project_root() / "data" / "metrics" / "SYS_metrics.json"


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


def revenue_growth(current: float, previous: float) -> float:
    return ((current - previous) / previous) * 100.0


def gross_profit_margin(gross_profit: float, revenue: float) -> float:
    return (gross_profit / revenue) * 100.0


def net_profit_margin(net_income: float, revenue: float) -> float:
    return (net_income / revenue) * 100.0


def debt_to_equity(total_liabilities: float, total_equity: float) -> float:
    """Total-liabilities-to-equity ratio (dataset definition)."""
    return total_liabilities / total_equity


def current_ratio(current_assets: float, current_liabilities: float) -> float:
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
) -> dict[str, Any]:
    return {
        "metric": name,
        "period": period,
        "value": value,
        "rounded": rounded,
        "unit": unit,
        "formula": formula,
        "inputs": inputs,
        "source": "computed",
    }


def calculate_metrics(cleaned: dict[str, Any]) -> dict[str, Any]:
    entity = cleaned.get("entity")
    periods_out: dict[str, Any] = {}

    for period in ("FY2024", "FY2025"):
        rev = _value(cleaned, period, "Revenue")
        gp = _value(cleaned, period, "GrossProfit")
        ni = _value(cleaned, period, "NetIncome")
        tl = _value(cleaned, period, "TotalLiabilities")
        te = _value(cleaned, period, "TotalEquity")
        ca = _value(cleaned, period, "CurrentAssets")
        cl = _value(cleaned, period, "CurrentLiabilities")

        metrics: dict[str, Any] = {}

        if rev is not None and gp is not None:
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
            )

        if rev is not None and ni is not None:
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
            )

        periods_out[period] = metrics

    # Growth requires two annual periods — never mix with quarters.
    rev_2025 = _value(cleaned, "FY2025", "Revenue")
    rev_2024 = _value(cleaned, "FY2024", "Revenue")
    if rev_2025 is not None and rev_2024 is not None and rev_2024 != 0:
        raw = revenue_growth(rev_2025, rev_2024)
        periods_out.setdefault("FY2025", {})["RevenueGrowth"] = _metric_record(
            name="RevenueGrowth",
            period="FY2025",
            value=raw,
            unit="percent",
            formula="(FY2025 Revenue - FY2024 Revenue) / FY2024 Revenue * 100",
            inputs=[
                _evidence(cleaned, "FY2025", "Revenue"),
                _evidence(cleaned, "FY2024", "Revenue"),
            ],
            rounded=round(raw, PCT_DECIMALS),
        )

    # Benchmark checks from the iteration brief (FY2025 headline + both-year table)
    benchmarks = {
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

    return {
        "entity": entity,
        "name": cleaned.get("name"),
        "currency": cleaned.get("currency"),
        "basis": cleaned.get("basis"),
        "period_kind": "annual",
        "comparison": "FY2025 vs FY2024",
        "metrics_by_period": periods_out,
        "headline_fy2025": {
            "RevenueGrowth": (periods_out.get("FY2025") or {}).get("RevenueGrowth", {}).get("rounded"),
            "GrossProfitMargin": (periods_out.get("FY2025") or {}).get("GrossProfitMargin", {}).get("rounded"),
            "NetProfitMargin": (periods_out.get("FY2025") or {}).get("NetProfitMargin", {}).get("rounded"),
            "DebtToEquity": (periods_out.get("FY2025") or {}).get("DebtToEquity", {}).get("rounded"),
            "CurrentRatio": (periods_out.get("FY2025") or {}).get("CurrentRatio", {}).get("rounded"),
        },
        "benchmarks": {
            "all_match": all_match,
            "results": benchmark_results,
        },
    }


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
