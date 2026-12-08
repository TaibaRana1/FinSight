"""FinSight Mid-2 report generation entrypoints (correct Final-iteration paths)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import sys as _sys

_FFI_ROOT = str(Path(__file__).resolve().parents[1])
if _FFI_ROOT not in _sys.path:
    _sys.path.insert(0, _FFI_ROOT)

from agents.orchestrator import generate_with_agents  # noqa: E402
from agents.writer_agent import llm_available  # noqa: E402
from run_context import get_context  # noqa: E402


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_clean_path() -> Path:
    return get_context().clean_path


def default_metrics_path() -> Path:
    return get_context().metrics_path


def default_reference_path() -> Path:
    return get_context().reference_path


def default_report_txt_path() -> Path:
    return get_context().report_txt_path


def default_report_json_path() -> Path:
    return get_context().report_json_path


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def build_claim_ledger(cleaned: dict[str, Any], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    ctx = get_context()
    cur, prior = ctx.cur, ctx.prev
    entity = cleaned.get("entity") or ctx.ticker

    def fmt_pkr_billions(value: float) -> str:
        return f"PKR {value / 1_000_000_000:,.1f} billion"

    def fmt_pct(value: float) -> str:
        return f"{value:.2f}%"

    def fmt_ratio(value: float) -> str:
        return f"{value:.2f}x"

    for period, metric in (
        (cur, "Revenue"),
        (prior, "Revenue"),
        (cur, "NetIncome"),
        (prior, "NetIncome"),
    ):
        if period is None:
            continue
        field = ((cleaned.get("periods") or {}).get(period) or {}).get("fields", {}).get(metric)
        if not field or field.get("value") is None:
            continue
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

    metric_specs = (
        (cur, "RevenueGrowth", "percent", fmt_pct),
        (cur, "GrossProfitMargin", "percent", fmt_pct),
        (prior, "GrossProfitMargin", "percent", fmt_pct),
        (cur, "NetProfitMargin", "percent", fmt_pct),
        (prior, "NetProfitMargin", "percent", fmt_pct),
        (cur, "DebtToEquity", "ratio", fmt_ratio),
        (prior, "DebtToEquity", "ratio", fmt_ratio),
        (cur, "CurrentRatio", "ratio", fmt_ratio),
        (prior, "CurrentRatio", "ratio", fmt_ratio),
    )
    for period, name, unit, formatter in metric_specs:
        if period is None:
            continue
        item = ((metrics.get("metrics_by_period") or {}).get(period) or {}).get(name)
        if not item or item.get("rounded") is None:
            continue
        claims.append(
            {
                "kind": "computed_metric",
                "metric": name,
                "period": period,
                "value": item["rounded"],
                "raw_value": item.get("value"),
                "display": formatter(float(item["rounded"])),
                "unit": unit,
                "evidence_id": f"{entity}-{period}-{name}",
                "input_evidence_ids": list(item.get("inputs") or []),
                "formula": item.get("formula"),
                "source": "computed",
            }
        )
    return claims


def generate_report_bundle(
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
    *,
    use_llm: bool = True,
    verification_feedback: list[dict[str, Any]] | None = None,
    sources: dict[str, Any] | None = None,
) -> dict[str, Any]:
    agent_result = generate_with_agents(
        cleaned,
        metrics,
        project_root=project_root(),
        reference_path=default_reference_path() if default_reference_path().exists() else None,
        sources=sources,
        use_llm=use_llm,
        verification_feedback=verification_feedback,
    )
    text = agent_result["report_text"]
    mode = agent_result["generation_mode"]
    claims = build_claim_ledger(cleaned, metrics)

    evidence_ids: list[str] = []
    seen: set[str] = set()
    for claim in claims:
        for eid in [claim.get("evidence_id"), *(claim.get("input_evidence_ids") or [])]:
            if eid and eid not in seen:
                seen.add(eid)
                evidence_ids.append(eid)

    return {
        "label": "FINSIGHT FINANCIAL ANALYSIS REPORT",
        "disclaimer": (
            "FinSight evidence-grounded analysis report. Not an official filing; "
            "not personalized investment advice."
        ),
        "generation_mode": mode,
        "mode_note": agent_result.get("mode_note"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "company": {
            "entity": cleaned.get("entity"),
            "name": cleaned.get("name"),
            "exchange": cleaned.get("exchange"),
            "basis": cleaned.get("basis"),
        },
        "periods": list(get_context().periods),
        "comparison": get_context().comparison,
        "currency": cleaned.get("currency"),
        "period_kind": "annual",
        "inputs": {
            "cleaned": str(default_clean_path()),
            "metrics": str(default_metrics_path()),
            "reference": str(default_reference_path()) if default_reference_path().exists() else None,
        },
        "agents": {
            "retriever_evidence_ids": agent_result["retriever"].get("evidence_id_count"),
            "reasoning_insight_count": len(agent_result["reasoning"].get("insights") or []),
            "consistency": agent_result["consistency"].get("summary"),
            "writer_mode": mode,
        },
        "agent_traces": {
            "reasoning": agent_result["reasoning"],
            "consistency": agent_result["consistency"],
        },
        "report_text": text,
        "claims": claims,
        "evidence_ids": evidence_ids,
        "headline_metrics_fy2025": metrics.get("headline_fy2025"),
        **({"current_period": get_context().cur, "prior_period": get_context().prev}
           if not get_context().legacy_sys else {}),
        "verification_feedback_applied": bool(verification_feedback),
        "llm_available": llm_available(),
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
    # Keep a compact JSON for UI (drop bulky traces optionally still included)
    txt_out.write_text(bundle["report_text"], encoding="utf-8")
    serializable = dict(bundle)
    with json_out.open("w", encoding="utf-8") as fh:
        json.dump(serializable, fh, indent=2)
        fh.write("\n")
    return txt_out, json_out


def run_writer(
    clean_path: Path | None = None,
    metrics_path: Path | None = None,
    *,
    use_llm: bool = True,
    verification_feedback: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cleaned = load_json(clean_path or default_clean_path())
    metrics = load_json(metrics_path or default_metrics_path())
    if not default_clean_path().exists() and clean_path is None:
        raise FileNotFoundError(
            f"Cleaned Mid-2 data not found at {default_clean_path()}. "
            "Run data_processing first."
        )
    bundle = generate_report_bundle(
        cleaned,
        metrics,
        use_llm=use_llm,
        verification_feedback=verification_feedback,
    )
    txt_out, json_out = save_report_bundle(bundle)
    bundle["_txt_path"] = str(txt_out)
    bundle["_json_path"] = str(json_out)
    return bundle


if __name__ == "__main__":
    result = run_writer(use_llm=True)
    print(result["report_text"][:2000])
    print(f"TXT -> {result['_txt_path']}")
    print(f"JSON -> {result['_json_path']}")
    print(f"mode={result['generation_mode']}")
