"""Generate a FinSight financial performance report from cleaned facts + metrics.

Uses a deterministic template by default. If ANTHROPIC_API_KEY is available and the
anthropic package is installed, an optional LLM path can be enabled — but it must still
only narrate values already present in the input JSON (no new calculations).
"""
from __future__ import annotations

import importlib.util
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_clean_path() -> Path:
    return project_root() / "data" / "clean" / "SYS_cleaned.json"


def default_metrics_path() -> Path:
    return project_root() / "data" / "metrics" / "SYS_metrics.json"


def default_report_txt_path() -> Path:
    return project_root() / "data" / "reports" / "generated" / "SYS_FY2025_report.txt"


def default_report_json_path() -> Path:
    return project_root() / "data" / "reports" / "generated" / "SYS_FY2025_report.json"


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def llm_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY")) and importlib.util.find_spec("anthropic") is not None


def fmt_pkr_billions(value: float) -> str:
    """Format PKR absolute amounts as billions with one decimal."""
    return f"PKR {value / 1_000_000_000:,.1f} billion"


def fmt_pct(value: float) -> str:
    return f"{value:.2f}%"


def fmt_ratio(value: float) -> str:
    return f"{value:.2f}x"


def _field(cleaned: dict[str, Any], period: str, metric: str) -> dict[str, Any]:
    field = ((cleaned.get("periods") or {}).get(period) or {}).get("fields", {}).get(metric)
    if not field or field.get("value") is None:
        raise KeyError(f"Missing required cleaned field: {period}.{metric}")
    return field


def _metric(metrics: dict[str, Any], period: str, name: str) -> dict[str, Any]:
    item = ((metrics.get("metrics_by_period") or {}).get(period) or {}).get(name)
    if not item or item.get("rounded") is None:
        raise KeyError(f"Missing required metric: {period}.{name}")
    return item


def build_claim_ledger(cleaned: dict[str, Any], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    """Structured numerical claims used in the report, with evidence references."""
    claims: list[dict[str, Any]] = []

    # Absolute figures cited in the narrative
    for period, metric in (
        ("FY2025", "Revenue"),
        ("FY2024", "Revenue"),
        ("FY2025", "NetIncome"),
        ("FY2024", "NetIncome"),
    ):
        field = _field(cleaned, period, metric)
        claims.append(
            {
                "kind": "source_fact",
                "metric": metric,
                "period": period,
                "value": field["value"],
                "display": fmt_pkr_billions(float(field["value"])),
                "unit": field.get("unit") or cleaned.get("currency") or "PKR",
                "evidence_id": field["evidence_id"],
                "source": field.get("source"),
                "pdf_page": field.get("pdf_page"),
            }
        )

    # Computed metrics cited in the narrative
    metric_specs = (
        ("FY2025", "RevenueGrowth", "percent", fmt_pct),
        ("FY2025", "GrossProfitMargin", "percent", fmt_pct),
        ("FY2024", "GrossProfitMargin", "percent", fmt_pct),
        ("FY2025", "NetProfitMargin", "percent", fmt_pct),
        ("FY2024", "NetProfitMargin", "percent", fmt_pct),
        ("FY2025", "DebtToEquity", "ratio", fmt_ratio),
        ("FY2024", "DebtToEquity", "ratio", fmt_ratio),
        ("FY2025", "CurrentRatio", "ratio", fmt_ratio),
        ("FY2024", "CurrentRatio", "ratio", fmt_ratio),
    )
    for period, name, unit, formatter in metric_specs:
        item = _metric(metrics, period, name)
        computed_id = f"SYS-{period}-{name}"
        claims.append(
            {
                "kind": "computed_metric",
                "metric": name,
                "period": period,
                "value": item["rounded"],
                "raw_value": item.get("value"),
                "display": formatter(float(item["rounded"])),
                "unit": unit,
                "evidence_id": computed_id,
                "input_evidence_ids": list(item.get("inputs") or []),
                "formula": item.get("formula"),
                "source": "computed",
            }
        )

    return claims


def template_report(cleaned: dict[str, Any], metrics: dict[str, Any]) -> str:
    entity = cleaned.get("entity", "SYS")
    name = cleaned.get("name", "Systems Limited")
    currency = cleaned.get("currency", "PKR")
    basis = cleaned.get("basis", "consolidated")

    rev_2025 = _field(cleaned, "FY2025", "Revenue")
    rev_2024 = _field(cleaned, "FY2024", "Revenue")
    ni_2025 = _field(cleaned, "FY2025", "NetIncome")
    ni_2024 = _field(cleaned, "FY2024", "NetIncome")

    growth = _metric(metrics, "FY2025", "RevenueGrowth")
    gpm_2025 = _metric(metrics, "FY2025", "GrossProfitMargin")
    gpm_2024 = _metric(metrics, "FY2024", "GrossProfitMargin")
    npm_2025 = _metric(metrics, "FY2025", "NetProfitMargin")
    npm_2024 = _metric(metrics, "FY2024", "NetProfitMargin")
    de_2025 = _metric(metrics, "FY2025", "DebtToEquity")
    de_2024 = _metric(metrics, "FY2024", "DebtToEquity")
    cr_2025 = _metric(metrics, "FY2025", "CurrentRatio")
    cr_2024 = _metric(metrics, "FY2024", "CurrentRatio")

    growth_id = "SYS-FY2025-RevenueGrowth"
    gpm25_id = "SYS-FY2025-GrossProfitMargin"
    gpm24_id = "SYS-FY2024-GrossProfitMargin"
    npm25_id = "SYS-FY2025-NetProfitMargin"
    npm24_id = "SYS-FY2024-NetProfitMargin"
    de25_id = "SYS-FY2025-DebtToEquity"
    de24_id = "SYS-FY2024-DebtToEquity"
    cr25_id = "SYS-FY2025-CurrentRatio"
    cr24_id = "SYS-FY2024-CurrentRatio"

    header = (
        "GENERATED TEST REPORT — FinSight auditing pipeline\n"
        "This document is a generated test report for FinSight's claim-extraction and "
        "verification workflow. It is not an official company filing and must not be "
        "treated as investment advice.\n"
        f"Company: {name} ({entity})\n"
        f"Basis: {basis}\n"
        f"Currency: {currency}\n"
        "Periods covered: FY2025 compared with FY2024\n"
        "Generation mode: template\n"
    )

    p1 = (
        f"In FY2025, {name} ({entity}) reported consolidated revenue of "
        f"{fmt_pkr_billions(float(rev_2025['value']))} [{rev_2025['evidence_id']}], "
        f"compared with {fmt_pkr_billions(float(rev_2024['value']))} in FY2024 "
        f"[{rev_2024['evidence_id']}]. Revenue growth in FY2025 versus FY2024 was "
        f"{fmt_pct(float(growth['rounded']))} [{growth_id}]."
    )

    p2 = (
        f"Profitability improved on a margin basis in FY2025. Gross profit margin was "
        f"{fmt_pct(float(gpm_2025['rounded']))} in FY2025 [{gpm25_id}], compared with "
        f"{fmt_pct(float(gpm_2024['rounded']))} in FY2024 [{gpm24_id}]. "
        f"Net profit margin was {fmt_pct(float(npm_2025['rounded']))} in FY2025 [{npm25_id}], "
        f"compared with {fmt_pct(float(npm_2024['rounded']))} in FY2024 [{npm24_id}]. "
        f"Profit for the year was {fmt_pkr_billions(float(ni_2025['value']))} in FY2025 "
        f"[{ni_2025['evidence_id']}], compared with "
        f"{fmt_pkr_billions(float(ni_2024['value']))} in FY2024 [{ni_2024['evidence_id']}]."
    )

    p3 = (
        f"Balance-sheet ratios for FY2025 show a debt-to-equity ratio "
        f"(total liabilities / total equity) of {fmt_ratio(float(de_2025['rounded']))} "
        f"[{de25_id}], compared with {fmt_ratio(float(de_2024['rounded']))} in FY2024 "
        f"[{de24_id}]. The current ratio was {fmt_ratio(float(cr_2025['rounded']))} in "
        f"FY2025 [{cr25_id}], compared with {fmt_ratio(float(cr_2024['rounded']))} in "
        f"FY2024 [{cr24_id}]. All figures above are stated in {currency} on a {basis} "
        f"annual basis; no quarterly figures are mixed into this comparison."
    )

    p4 = (
        "This report uses only values present in FinSight's cleaned financial dataset and "
        "pre-computed metrics files. No additional metrics were calculated here, and no "
        "investment recommendation or forward-looking prediction is made."
    )

    return "\n".join([header, "", p1, "", p2, "", p3, "", p4, ""])


LLM_SYSTEM = """You are a financial analyst writing a short factual company report for FinSight.
Rules:
- Use ONLY the facts and metrics in the provided JSON. Never calculate, estimate, or invent numbers.
- Write 3-4 short paragraphs covering FY2025 vs FY2024 performance, profitability, and balance sheet ratios.
- After EVERY number, cite its evidence_id in square brackets.
- Name the reporting period in every sentence that contains a number.
- Currency is PKR. Do not give investment advice or predictions.
- Begin with a one-line label that this is a generated test report for FinSight's auditing pipeline.
"""


def llm_report(cleaned: dict[str, Any], metrics: dict[str, Any]) -> str:
    import anthropic

    payload = {
        "entity": cleaned.get("entity"),
        "name": cleaned.get("name"),
        "currency": cleaned.get("currency"),
        "basis": cleaned.get("basis"),
        "claims": build_claim_ledger(cleaned, metrics),
        "headline_fy2025": metrics.get("headline_fy2025"),
    }
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=os.getenv("FINSIGHT_MODEL", "claude-sonnet-4-5"),
        max_tokens=1200,
        system=LLM_SYSTEM,
        messages=[{"role": "user", "content": json.dumps(payload)}],
    )
    return "".join(block.text for block in msg.content if block.type == "text").strip() + "\n"


def generate_report_bundle(
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
    *,
    use_llm: bool = True,
) -> dict[str, Any]:
    mode = "template"
    if use_llm and llm_available():
        text = llm_report(cleaned, metrics)
        mode = "llm"
    else:
        text = template_report(cleaned, metrics)

    claims = build_claim_ledger(cleaned, metrics)
    evidence_ids = []
    for claim in claims:
        evidence_ids.append(claim["evidence_id"])
        for eid in claim.get("input_evidence_ids") or []:
            evidence_ids.append(eid)
    # stable unique order
    seen: set[str] = set()
    unique_evidence_ids: list[str] = []
    for eid in evidence_ids:
        if eid and eid not in seen:
            seen.add(eid)
            unique_evidence_ids.append(eid)

    return {
        "label": "GENERATED TEST REPORT — FinSight auditing pipeline",
        "disclaimer": (
            "This is a generated test report for FinSight's claim-extraction and verification "
            "workflow. It is not an official company filing and is not investment advice."
        ),
        "generation_mode": mode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "company": {
            "entity": cleaned.get("entity"),
            "name": cleaned.get("name"),
            "exchange": cleaned.get("exchange"),
            "basis": cleaned.get("basis"),
        },
        "periods": ["FY2024", "FY2025"],
        "comparison": "FY2025 vs FY2024",
        "currency": cleaned.get("currency"),
        "period_kind": "annual",
        "inputs": {
            "cleaned": str(default_clean_path()),
            "metrics": str(default_metrics_path()),
        },
        "report_text": text,
        "claims": claims,
        "evidence_ids": unique_evidence_ids,
        "headline_metrics_fy2025": metrics.get("headline_fy2025"),
    }


def save_report_bundle(
    bundle: dict[str, Any],
    txt_path: Path | None = None,
    json_path: Path | None = None,
) -> tuple[Path, Path]:
    txt_out = txt_path or default_report_txt_path()
    json_out = json_path or default_report_json_path()
    txt_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.parent.mkdir(parents=True, exist_ok=True)

    txt_out.write_text(bundle["report_text"], encoding="utf-8")
    with json_out.open("w", encoding="utf-8") as fh:
        json.dump(bundle, fh, indent=2)
        fh.write("\n")
    return txt_out, json_out


def run_writer(
    clean_path: Path | None = None,
    metrics_path: Path | None = None,
    *,
    use_llm: bool = True,
) -> dict[str, Any]:
    cleaned = load_json(clean_path or default_clean_path())
    metrics = load_json(metrics_path or default_metrics_path())
    bundle = generate_report_bundle(cleaned, metrics, use_llm=use_llm)
    txt_out, json_out = save_report_bundle(bundle)
    bundle["_txt_path"] = str(txt_out)
    bundle["_json_path"] = str(json_out)
    return bundle


if __name__ == "__main__":
    result = run_writer()
    print(result["report_text"])
    print(f"TXT -> {result['_txt_path']}")
    print(f"JSON -> {result['_json_path']}")
    print(f"mode={result['generation_mode']}")
