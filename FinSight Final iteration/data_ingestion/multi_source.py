"""Multi-source loaders for FinSight Mid-2.

Keeps source-specific schemas separate. News / market / industry are NOT forced
into financial-statement field slots.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .pdf_statements import (
    default_ingestion_dir,
    default_reports_dir,
    draft_raw_from_extractions,
    extract_statements_from_pdf,
    project_root,
    save_json,
)


@dataclass
class SourceBundle:
    """Container for heterogeneous Mid-2 source material."""

    entity: str
    statements: list[dict[str, Any]] = field(default_factory=list)
    quarterly: list[dict[str, Any]] = field(default_factory=list)
    news: list[dict[str, Any]] = field(default_factory=list)
    market: list[dict[str, Any]] = field(default_factory=list)
    industry: list[dict[str, Any]] = field(default_factory=list)
    draft_raw: dict[str, Any] | None = None
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity": self.entity,
            "generated_at": self.generated_at,
            "statements": self.statements,
            "quarterly": self.quarterly,
            "news": self.news,
            "market": self.market,
            "industry": self.industry,
            "draft_raw": self.draft_raw,
            "counts": {
                "statements": len(self.statements),
                "quarterly": len(self.quarterly),
                "news": len(self.news),
                "market": len(self.market),
                "industry": len(self.industry),
            },
        }


def sources_root() -> Path:
    return project_root() / "data" / "sources"


def _load_json_dir(path: Path) -> list[dict[str, Any]]:
    if not path.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    for file in sorted(path.glob("*.json")):
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            rows.append(
                {
                    "source_file": file.name,
                    "ok": False,
                    "error": str(exc),
                    "needs_review": True,
                }
            )
            continue
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    item.setdefault("source_file", file.name)
                    rows.append(item)
        elif isinstance(data, dict):
            data.setdefault("source_file", file.name)
            rows.append(data)
    return rows


def classify_pdf_name(name: str) -> str:
    low = name.lower()
    if "annual" in low:
        return "annual"
    if any(tok in low for tok in ("quarter", "q1", "q2", "q3", "q4", "half-year", "hy ", " hy")):
        return "quarterly"
    if "investor" in low or "brief" in low or "deck" in low:
        return "investor_deck"
    return "other"


def ingest_statement_pdfs(
    *,
    entity: str = "SYS",
    entity_name: str = "Systems Limited",
    reports_dir: Path | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    directory = reports_dir or default_reports_dir()
    pdfs = sorted(directory.glob("*.pdf"))
    # Prefer annual statements first so --pdf-limit still exercises statement extraction.
    pdfs.sort(key=lambda p: (0 if classify_pdf_name(p.name) == "annual" else 1, p.name.lower()))
    results: list[dict[str, Any]] = []
    for pdf in pdfs:
        kind = classify_pdf_name(pdf.name)
        if kind not in {"annual", "quarterly", "investor_deck", "other"}:
            continue
        try:
            # Cap pages for speed on huge annual reports; statements are usually mid/late.
            extracted = extract_statements_from_pdf(
                pdf,
                entity=entity,
                entity_name=entity_name,
                max_pages=None if kind == "annual" else 80,
            )
            extracted["document_kind"] = kind
            results.append(extracted)
        except Exception as exc:  # noqa: BLE001 — surface per-file failure, continue others
            results.append(
                {
                    "ok": False,
                    "source_document": pdf.name,
                    "source_path": str(pdf),
                    "document_kind": kind,
                    "error": str(exc),
                    "needs_review": True,
                }
            )
        if limit is not None and len(results) >= limit:
            break
    return results


def ensure_sample_auxiliary_sources(entity: str = "SYS") -> None:
    """Create empty-but-valid source folders and optional sample stubs if missing.

    Does not invent financial statement numbers. Sample news/market files are
    clearly labeled as illustrative metadata for multi-source architecture demos.
    """
    news_dir = sources_root() / "news"
    market_dir = sources_root() / "market"
    industry_dir = sources_root() / "industry"
    for path in (news_dir, market_dir, industry_dir):
        path.mkdir(parents=True, exist_ok=True)

    news_sample = news_dir / f"{entity}_announcements.json"
    if not news_sample.exists():
        save_json(
            {
                "entity": entity,
                "source_type": "news_announcements",
                "note": (
                    "Placeholder registry for company announcements. Replace with "
                    "real scraped/filing-derived items. Not used as statement evidence."
                ),
                "items": [
                    {
                        "date": "2026-02-15",
                        "headline": "Systems Limited publishes Annual Report 2025",
                        "period_refs": ["FY2025"],
                        "url_or_file": "data/reports/Systems Limited-Annual Report 2025.pdf",
                        "summary": "Official annual report release for year ended 31 December 2025.",
                        "needs_review": False,
                    }
                ],
            },
            news_sample,
        )

    market_sample = market_dir / f"{entity}_market.json"
    if not market_sample.exists():
        save_json(
            {
                "entity": entity,
                "source_type": "market_data",
                "exchange": "PSX",
                "currency": "PKR",
                "note": (
                    "Illustrative market metadata container. Populate with real closes "
                    "from a market feed. Not a substitute for audited statements."
                ),
                "observations": [],
            },
            market_sample,
        )

    industry_sample = industry_dir / f"{entity}_industry.json"
    if not industry_sample.exists():
        save_json(
            {
                "entity": entity,
                "source_type": "industry_reports",
                "note": "Container for industry/peer context. Empty until curated sources are added.",
                "items": [],
            },
            industry_sample,
        )


def load_all_sources(
    *,
    entity: str = "SYS",
    entity_name: str = "Systems Limited",
    ingest_pdfs: bool = True,
    pdf_limit: int | None = None,
    save: bool = True,
) -> SourceBundle:
    ensure_sample_auxiliary_sources(entity)

    statements: list[dict[str, Any]] = []
    quarterly: list[dict[str, Any]] = []
    if ingest_pdfs:
        for item in ingest_statement_pdfs(
            entity=entity,
            entity_name=entity_name,
            limit=pdf_limit,
        ):
            kind = item.get("document_kind")
            if kind == "annual":
                statements.append(item)
            else:
                quarterly.append(item)

    # Prefer annual drafts for statement raw JSON
    annual_ok = [s for s in statements if s.get("ok")]
    draft = draft_raw_from_extractions(
        annual_ok,
        entity=entity,
        name=entity_name,
        accepted_only=False,
    ) if annual_ok else None

    bundle = SourceBundle(
        entity=entity,
        statements=statements,
        quarterly=quarterly,
        news=_load_json_dir(sources_root() / "news"),
        market=_load_json_dir(sources_root() / "market"),
        industry=_load_json_dir(sources_root() / "industry"),
        draft_raw=draft,
    )

    if save:
        out_dir = default_ingestion_dir()
        out_dir.mkdir(parents=True, exist_ok=True)
        save_json(bundle.to_dict(), out_dir / f"{entity}_source_bundle.json")
        if draft is not None:
            save_json(draft, out_dir / f"{entity}_draft_raw_from_pdf.json")
    return bundle


def merge_draft_with_curated(
    curated_raw: dict[str, Any],
    draft_raw: dict[str, Any] | None,
) -> dict[str, Any]:
    """Attach PDF-draft candidates as review metadata without overwriting curated values."""
    if not draft_raw:
        return curated_raw
    merged = json.loads(json.dumps(curated_raw))  # deep copy via JSON
    merged.setdefault("ingestion", {})
    merged["ingestion"]["pdf_draft_attached_at"] = datetime.now(timezone.utc).isoformat()
    merged["ingestion"]["pdf_draft_flags"] = list(draft_raw.get("ingestion_flags") or [])
    review: dict[str, Any] = {}
    for period, block in (draft_raw.get("periods") or {}).items():
        review[period] = {}
        curated_fields = ((merged.get("periods") or {}).get(period) or {}).get("fields") or {}
        for metric, field in (block.get("fields") or {}).items():
            curated = curated_fields.get(metric) or {}
            entry = {
                "draft_value": field.get("value"),
                "draft_confidence": field.get("confidence"),
                "needs_review": field.get("needs_review"),
                "pdf_page": field.get("pdf_page"),
                "source_document": field.get("source"),
                "curated_value": curated.get("value"),
                "values_agree": None,
            }
            if curated.get("value") is not None and field.get("value") is not None:
                # Exact/near-exact PKR match (restatement deltas are often << 0.5%).
                cval = float(curated["value"])
                dval = float(field["value"])
                entry["values_agree"] = abs(cval - dval) <= 1.0
                if entry["values_agree"] is False:
                    entry["needs_review"] = True
                    entry["note"] = (
                        "Draft disagrees with curated working values. "
                        "For AR2024 this may be a genuine restatement difference."
                    )
            review[period][metric] = entry
    merged["ingestion"]["pdf_draft_review"] = review
    return merged
