"""Retriever Agent — gather evidence packets for report generation."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _load_optional(path: Path) -> dict[str, Any] | list[Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def retrieve_evidence(
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
    *,
    project_root: Path,
    sources: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return structured evidence with IDs, periods, and optional aux sources."""
    entity = cleaned.get("entity") or "SYS"
    facts: list[dict[str, Any]] = []
    for record in cleaned.get("records") or []:
        if record.get("missing"):
            continue
        facts.append(
            {
                "kind": "source_fact",
                "entity": record.get("entity") or entity,
                "metric": record.get("metric"),
                "period": record.get("period"),
                "value": record.get("value"),
                "unit": record.get("unit"),
                "evidence_id": record.get("evidence_id"),
                "source": record.get("source"),
                "pdf_page": record.get("pdf_page"),
            }
        )

    computed: list[dict[str, Any]] = []
    for period, block in (metrics.get("metrics_by_period") or {}).items():
        for name, payload in (block or {}).items():
            computed.append(
                {
                    "kind": "computed_metric",
                    "metric": name,
                    "period": period,
                    "value": payload.get("value"),
                    "rounded": payload.get("rounded"),
                    "unit": payload.get("unit"),
                    "formula": payload.get("formula"),
                    "inputs": payload.get("inputs") or [],
                    "evidence_id": f"{entity}-{period}-{name}",
                    "source": "computed",
                }
            )

    news_items: list[dict[str, Any]] = []
    market_items: list[dict[str, Any]] = []
    industry_items: list[dict[str, Any]] = []

    if sources:
        for row in sources.get("news") or []:
            if isinstance(row, dict):
                news_items.extend(row.get("items") or [row])
        for row in sources.get("market") or []:
            if isinstance(row, dict):
                market_items.extend(row.get("observations") or [])
                if not row.get("observations"):
                    market_items.append(
                        {
                            "note": row.get("note"),
                            "exchange": row.get("exchange"),
                            "source_type": row.get("source_type"),
                        }
                    )
        for row in sources.get("industry") or []:
            if isinstance(row, dict):
                industry_items.extend(row.get("items") or [])

    # Fallback: read source folders if not passed in
    if not sources:
        news_path = project_root / "data" / "sources" / "news" / f"{entity}_announcements.json"
        market_path = project_root / "data" / "sources" / "market" / f"{entity}_market.json"
        industry_path = project_root / "data" / "sources" / "industry" / f"{entity}_industry.json"
        news_doc = _load_optional(news_path)
        market_doc = _load_optional(market_path)
        industry_doc = _load_optional(industry_path)
        if isinstance(news_doc, dict):
            news_items = list(news_doc.get("items") or [])
        if isinstance(market_doc, dict):
            market_items = list(market_doc.get("observations") or [])
        if isinstance(industry_doc, dict):
            industry_items = list(industry_doc.get("items") or [])

    return {
        "agent": "retriever",
        "entity": entity,
        "name": cleaned.get("name"),
        "currency": cleaned.get("currency"),
        "basis": cleaned.get("basis"),
        "facts": facts,
        "computed_metrics": computed,
        "headline_fy2025": metrics.get("headline_fy2025") or {},
        "news": news_items,
        "market": market_items,
        "industry": industry_items,
        "evidence_id_count": len({f.get("evidence_id") for f in facts if f.get("evidence_id")})
        + len({c.get("evidence_id") for c in computed if c.get("evidence_id")}),
    }
