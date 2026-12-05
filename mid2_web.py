"""Read-only Mid-2 (FinSight Final iteration) loaders for the Flask UI.

Serves completed SYS pipeline JSON/TXT. Does not re-run Mid-2 processing.
Exposes independent verification (primary), generation closed-loop verification,
value_basis, and restatement differences.
"""
from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "FinSight Final iteration" / "data"

REPORT_TXT = DATA / "reports" / "generated" / "SYS_FY2025_report.txt"
REPORT_JSON = DATA / "reports" / "generated" / "SYS_FY2025_report.json"
CLAIMS_JSON = DATA / "claims" / "SYS_FY2025_claims.json"
CLEAN_JSON = DATA / "clean" / "SYS_cleaned.json"
METRICS_JSON = DATA / "metrics" / "SYS_metrics.json"
VERIFY_JSON = DATA / "verification" / "SYS_FY2025_verification.json"
INDEPENDENT_VERIFY_JSON = DATA / "verification" / "SYS_FY2025_independent_verification.json"
REFERENCE_JSON = DATA / "reference" / "SYS_independent_reference.json"

REQUIRED = (REPORT_TXT, CLAIMS_JSON, CLEAN_JSON, METRICS_JSON, VERIFY_JSON)

STATUS_COLORS = {
    "Supported": "#1b7f4a",
    "Contradicted": "#b42318",
    "Unverifiable": "#b54708",
}
STATUS_BG = {
    "Supported": "#e8f7ef",
    "Contradicted": "#fdecea",
    "Unverifiable": "#fff4e5",
}


def available() -> bool:
    return all(path.exists() for path in REQUIRED)


def missing_files() -> list[str]:
    return [path.name for path in REQUIRED if not path.exists()]


def fmt_claim_value(value: Any, unit: str) -> str:
    if value is None:
        return "—"
    u = (unit or "").lower()
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if u in {"%", "percent"}:
        return f"{number:.2f}%"
    if u in {"x", "ratio"}:
        return f"{number:.2f}x"
    if "billion" in u:
        return f"PKR {number:.2f} billion"
    if "million" in u:
        return f"PKR {number:.2f} million"
    if u == "pkr":
        return f"PKR {number:,.0f}"
    return f"{number}"


def fmt_cleaned_value(value: Any, unit: str) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if (unit or "").upper() == "PKR":
        return f"PKR {number / 1_000_000_000:.2f}B"
    return fmt_claim_value(number, unit or "")


def status_by_evidence(results: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for row in results:
        status = row.get("status") or "Unverifiable"
        for eid in row.get("evidence_ids") or []:
            prev = mapping.get(eid)
            if prev == "Contradicted":
                continue
            if status == "Contradicted" or prev is None:
                mapping[eid] = status
            elif prev == "Unverifiable" and status == "Supported":
                mapping[eid] = status
    return mapping


def highlight_report(report_text: str, evidence_status: dict[str, str]) -> str:
    escaped = html.escape(report_text)

    def repl(match: re.Match) -> str:
        eid = match.group(1)
        status = evidence_status.get(eid, "Unverifiable")
        color = STATUS_COLORS.get(status, "#444")
        bg = STATUS_BG.get(status, "#f5f5f5")
        return (
            f'<span class="mid2-eid mid2-eid--{status.lower()}" '
            f'style="background:{bg};color:{color};padding:1px 5px;'
            f'border-radius:4px;font-weight:600;border:1px solid {color}33;">'
            f"[{html.escape(eid)}]</span>"
        )

    return re.sub(r"\[([A-Z0-9-]+)\]", repl, escaped).replace("\n", "<br>")


def build_evidence_rows(cleaned: dict, metrics: dict) -> list[dict]:
    rows: list[dict] = []
    for record in cleaned.get("records") or []:
        rows.append(
            {
                "kind": "source_fact",
                "evidence_id": record.get("evidence_id"),
                "metric": record.get("metric"),
                "period": record.get("period"),
                "value_display": fmt_cleaned_value(record.get("value"), record.get("unit") or ""),
                "unit": record.get("unit"),
                "source": record.get("source"),
                "pdf_page": record.get("pdf_page"),
                "value_basis": record.get("value_basis") or "—",
                "formula": None,
                "inputs": [],
            }
        )
    entity = metrics.get("entity") or cleaned.get("entity") or "SYS"
    for period, block in (metrics.get("metrics_by_period") or {}).items():
        for metric_name, payload in (block or {}).items():
            rows.append(
                {
                    "kind": "computed_metric",
                    "evidence_id": f"{entity}-{period}-{metric_name}",
                    "metric": metric_name,
                    "period": period,
                    "value_display": fmt_claim_value(
                        payload.get("rounded", payload.get("value")),
                        payload.get("unit") or "",
                    ),
                    "unit": payload.get("unit"),
                    "source": "computed",
                    "pdf_page": None,
                    "value_basis": payload.get("value_basis") or "restated_working",
                    "formula": payload.get("formula"),
                    "inputs": payload.get("inputs") or [],
                }
            )
    dual = metrics.get("dual_basis_fy2024_ratios") or {}
    for basis, block in dual.items():
        for metric_name, payload in (block or {}).items():
            rows.append(
                {
                    "kind": "dual_basis_ratio",
                    "evidence_id": f"{entity}-FY2024-{metric_name}-{basis}",
                    "metric": metric_name,
                    "period": "FY2024",
                    "value_display": fmt_claim_value(
                        payload.get("rounded", payload.get("value")),
                        payload.get("unit") or "",
                    ),
                    "unit": payload.get("unit"),
                    "source": payload.get("source_document") or "computed",
                    "pdf_page": None,
                    "value_basis": basis,
                    "formula": payload.get("formula"),
                    "inputs": payload.get("inputs") or [],
                }
            )
    return rows


def _summary_from_verification(verification: dict[str, Any] | None) -> dict[str, Any]:
    if not verification:
        return {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unverifiable": 0,
            "trust_score": None,
        }
    results = verification.get("results") or []
    summary = verification.get("summary") or {}
    total = int(summary.get("total_claims") or len(results) or 0) or 1
    supported = int(summary.get("supported") or 0)
    trust = round(100.0 * supported / total, 1) if total else None
    return {
        "total_claims": summary.get("total_claims", len(results)),
        "supported": summary.get("supported", 0),
        "contradicted": summary.get("contradicted", 0),
        "unverifiable": summary.get("unverifiable", 0),
        "trust_score": trust,
    }


def _verify_rows(results: list[dict]) -> list[dict]:
    verify_rows = []
    for row in results:
        temporal = row.get("temporal_check") or {}
        provenance = row.get("provenance_check") or {}
        verify_rows.append(
            {
                "claim_id": row.get("claim_id"),
                "metric": row.get("metric"),
                "period": row.get("period"),
                "value_basis": row.get("value_basis")
                or provenance.get("claim_value_basis")
                or "—",
                "claimed_display": fmt_claim_value(row.get("claimed_value"), row.get("unit") or ""),
                "verified_display": fmt_claim_value(
                    row.get("verified_value"), row.get("unit") or ""
                ),
                "status": row.get("status"),
                "verification_mode": row.get("verification_mode") or "generation",
                "temporal_ok": bool(temporal.get("passed")),
                "source": row.get("source"),
                "pdf_page": row.get("pdf_page"),
                "evidence_ids": row.get("evidence_ids") or [],
                "reason": row.get("reason"),
            }
        )
    return verify_rows


def unresolved_rows(results: list[dict]) -> list[dict]:
    out = []
    for row in results or []:
        if row.get("status") in {"Contradicted", "Unverifiable"}:
            out.append(
                {
                    "claim_id": row.get("claim_id"),
                    "metric": row.get("metric"),
                    "period": row.get("period"),
                    "value_basis": row.get("value_basis") or "—",
                    "status": row.get("status"),
                    "verification_mode": row.get("verification_mode") or "—",
                    "reason": row.get("reason"),
                }
            )
    return out


def restatement_diff_rows(reference: dict | None) -> list[dict]:
    if not reference:
        return []
    rows = []
    for diff in reference.get("cross_source_differences_vs_generation") or []:
        rows.append(
            {
                "period": diff.get("period"),
                "metric": diff.get("metric"),
                "generation_restated": diff.get("generation_value"),
                "reference_original": diff.get("reference_value"),
                "delta": diff.get("delta"),
                "status": diff.get("status"),
                "independence": diff.get("independence"),
            }
        )
    return rows


def _dual_basis_summary(metrics: dict) -> dict[str, Any]:
    dual = metrics.get("dual_basis_fy2024_ratios") or {}
    out: dict[str, Any] = {"original": {}, "restated": {}}
    for basis in ("original", "restated"):
        for name, payload in (dual.get(basis) or {}).items():
            out[basis][name] = {
                "rounded": payload.get("rounded"),
                "unit": payload.get("unit"),
                "value_basis": payload.get("value_basis") or basis,
                "source_document": payload.get("source_document"),
            }
    return out


@lru_cache(maxsize=1)
def load_bundle() -> dict[str, Any]:
    if not available():
        raise FileNotFoundError("Mid-2 outputs missing: " + ", ".join(missing_files()))

    cleaned = json.loads(CLEAN_JSON.read_text(encoding="utf-8"))
    metrics = json.loads(METRICS_JSON.read_text(encoding="utf-8"))
    claims_doc = json.loads(CLAIMS_JSON.read_text(encoding="utf-8"))
    generation = json.loads(VERIFY_JSON.read_text(encoding="utf-8"))
    independent = None
    independent_available = INDEPENDENT_VERIFY_JSON.exists()
    if independent_available:
        independent = json.loads(INDEPENDENT_VERIFY_JSON.read_text(encoding="utf-8"))
    reference = None
    if REFERENCE_JSON.exists():
        reference = json.loads(REFERENCE_JSON.read_text(encoding="utf-8"))

    report_meta = (
        json.loads(REPORT_JSON.read_text(encoding="utf-8")) if REPORT_JSON.exists() else {}
    )
    report_text = REPORT_TXT.read_text(encoding="utf-8")

    primary_results = (independent or generation).get("results") or []
    generation_results = generation.get("results") or []
    evidence_status = status_by_evidence(primary_results)
    status_by_claim = {row.get("claim_id"): row for row in primary_results}

    claims = claims_doc.get("claims") or []
    claim_rows = []
    for claim in claims:
        cid = claim.get("claim_id")
        status_row = status_by_claim.get(cid) or {}
        claim_rows.append(
            {
                "claim_id": cid,
                "metric": claim.get("metric"),
                "claimed_display": fmt_claim_value(
                    claim.get("claimed_value"), claim.get("unit") or ""
                ),
                "period": claim.get("period"),
                "value_basis": claim.get("value_basis") or "—",
                "source_filing": claim.get("source_filing") or "—",
                "comparison_period": claim.get("comparison_period") or "—",
                "evidence_id": claim.get("evidence_id"),
                "status": status_row.get("status", "—"),
                "verification_mode": status_row.get("verification_mode") or "—",
            }
        )

    snapshot: dict[str, dict] = {}
    for row in primary_results:
        key = row.get("metric_key") or row.get("metric")
        snapshot.setdefault(key, {})[row.get("period")] = {
            "v": row.get("verified_value"),
            "status": row.get("status"),
            "id": (row.get("evidence_ids") or [None])[0],
            "page": row.get("pdf_page"),
            "src": row.get("source"),
            "basis": row.get("value_basis"),
        }

    independent_summary = _summary_from_verification(independent)
    generation_summary = _summary_from_verification(generation)
    # Dashboard KPIs: independent primary when available
    summary = independent_summary if independent_available else generation_summary

    return {
        "available": True,
        "snapshot": snapshot,
        "company": {
            "ticker": metrics.get("entity") or "SYS",
            "name": metrics.get("name") or "Systems Limited",
            "currency": metrics.get("currency") or cleaned.get("currency") or "PKR",
            "basis": metrics.get("basis") or cleaned.get("basis") or "consolidated",
            "period_kind": metrics.get("period_kind") or "annual",
            "comparison": metrics.get("comparison") or "FY2025 vs FY2024",
        },
        "headline": metrics.get("headline_fy2025") or {},
        "dual_basis_fy2024": _dual_basis_summary(metrics),
        "summary": summary,
        "independent_summary": independent_summary,
        "generation_summary": generation_summary,
        "independent_verification_available": independent_available,
        "report": {
            "text": report_text,
            "html": highlight_report(report_text, evidence_status),
            "generation_mode": report_meta.get("generation_mode", "template"),
            "filename": REPORT_TXT.name,
        },
        "claims": claim_rows,
        "verification": _verify_rows(primary_results),
        "independent_verification": _verify_rows(primary_results)
        if independent_available
        else [],
        "generation_verification": _verify_rows(generation_results),
        "unresolved": unresolved_rows(primary_results),
        "restatement_diffs": restatement_diff_rows(reference),
        "reference_meta": {
            "generated_at": (reference or {}).get("generated_at"),
            "role": (reference or {}).get("role"),
            "independence_summary": (reference or {}).get("independence_summary"),
        },
        "evidence": build_evidence_rows(cleaned, metrics),
        "paths": {
            "report": str(REPORT_TXT.relative_to(ROOT)),
            "claims": str(CLAIMS_JSON.relative_to(ROOT)),
            "cleaned": str(CLEAN_JSON.relative_to(ROOT)),
            "metrics": str(METRICS_JSON.relative_to(ROOT)),
            "verification": str(VERIFY_JSON.relative_to(ROOT)),
            "independent_verification": str(INDEPENDENT_VERIFY_JSON.relative_to(ROOT)),
            "reference": str(REFERENCE_JSON.relative_to(ROOT)),
        },
    }
