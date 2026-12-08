"""Load Mid-2 / Iteration-2 SYS pipeline outputs for the LEGACY Mid-2 Streamlit UI.

SYS-only by design (curated FY2025 reference files). The multi-company loader used by the
primary Flask /mid2 interface is ``mid2_web.py`` at the repository root.
"""
from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

REPORT_TXT = DATA / "reports" / "generated" / "SYS_FY2025_report.txt"
REPORT_JSON = DATA / "reports" / "generated" / "SYS_FY2025_report.json"
CLAIMS_JSON = DATA / "claims" / "SYS_FY2025_claims.json"
CLEAN_JSON = DATA / "clean" / "SYS_cleaned.json"
METRICS_JSON = DATA / "metrics" / "SYS_metrics.json"
VERIFY_JSON = DATA / "verification" / "SYS_FY2025_verification.json"
INDEPENDENT_VERIFY_JSON = DATA / "verification" / "SYS_FY2025_independent_verification.json"
REFERENCE_JSON = DATA / "reference" / "SYS_independent_reference.json"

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
    return all(p.exists() for p in (REPORT_TXT, CLAIMS_JSON, CLEAN_JSON, METRICS_JSON, VERIFY_JSON))


def missing_files() -> list[str]:
    return [p.name for p in (REPORT_TXT, CLAIMS_JSON, CLEAN_JSON, METRICS_JSON, VERIFY_JSON) if not p.exists()]


@lru_cache(maxsize=1)
def load_bundle() -> dict[str, Any]:
    if not available():
        raise FileNotFoundError("Mid-2 outputs missing: " + ", ".join(missing_files()))
    independent = None
    independent_available = INDEPENDENT_VERIFY_JSON.exists()
    if independent_available:
        independent = json.loads(INDEPENDENT_VERIFY_JSON.read_text(encoding="utf-8"))
    reference = None
    if REFERENCE_JSON.exists():
        reference = json.loads(REFERENCE_JSON.read_text(encoding="utf-8"))
    return {
        "cleaned": json.loads(CLEAN_JSON.read_text(encoding="utf-8")),
        "metrics": json.loads(METRICS_JSON.read_text(encoding="utf-8")),
        "claims_doc": json.loads(CLAIMS_JSON.read_text(encoding="utf-8")),
        "verification": json.loads(VERIFY_JSON.read_text(encoding="utf-8")),
        "independent_verification": independent,
        "independent_verification_available": independent_available,
        "reference": reference,
        "report_meta": json.loads(REPORT_JSON.read_text(encoding="utf-8")) if REPORT_JSON.exists() else {},
        "report_text": REPORT_TXT.read_text(encoding="utf-8"),
        "paths": {
            "report": str(REPORT_TXT),
            "claims": str(CLAIMS_JSON),
            "cleaned": str(CLEAN_JSON),
            "metrics": str(METRICS_JSON),
            "verification": str(VERIFY_JSON),
            "independent_verification": str(INDEPENDENT_VERIFY_JSON),
            "reference": str(REFERENCE_JSON),
        },
    }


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


def build_evidence_index(cleaned: dict, metrics: dict) -> dict[str, dict]:
    index: dict[str, dict] = {}
    for record in cleaned.get("records") or []:
        eid = record.get("evidence_id")
        if eid:
            index[eid] = {
                "kind": "source_fact",
                "evidence_id": eid,
                "metric": record.get("metric"),
                "period": record.get("period"),
                "value": record.get("value"),
                "unit": record.get("unit"),
                "source": record.get("source"),
                "pdf_page": record.get("pdf_page"),
                "statement": record.get("statement"),
                "inputs": [],
                "formula": None,
            }
    entity = metrics.get("entity") or cleaned.get("entity") or "SYS"
    for period, block in (metrics.get("metrics_by_period") or {}).items():
        for metric_name, payload in (block or {}).items():
            eid = f"{entity}-{period}-{metric_name}"
            index[eid] = {
                "kind": "computed_metric",
                "evidence_id": eid,
                "metric": metric_name,
                "period": period,
                "value": payload.get("value"),
                "rounded": payload.get("rounded"),
                "unit": payload.get("unit"),
                "source": "computed",
                "pdf_page": None,
                "statement": None,
                "inputs": payload.get("inputs") or [],
                "formula": payload.get("formula"),
            }
    return index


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
            f'<span style="background:{bg};color:{color};padding:1px 5px;'
            f'border-radius:4px;font-weight:600;border:1px solid {color}33;">'
            f"[{html.escape(eid)}]</span>"
        )

    return re.sub(r"\[([A-Za-z0-9_-]+)\]", repl, escaped).replace("\n", "<br>")


def claims_dataframe(claims: list[dict], status_by_claim: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for claim in claims:
        cid = claim.get("claim_id")
        status = (status_by_claim.get(cid) or {}).get("status", "—")
        rows.append(
            {
                "Claim ID": cid,
                "Metric": claim.get("metric"),
                "Claimed": fmt_claim_value(claim.get("claimed_value"), claim.get("unit") or ""),
                "Period": claim.get("period"),
                "Basis": claim.get("value_basis") or "—",
                "Filing": claim.get("source_filing") or "—",
                "Compare": claim.get("comparison_period") or "—",
                "Evidence ID": claim.get("evidence_id"),
                "Status": status,
            }
        )
    return pd.DataFrame(rows)


def verification_dataframe(results: list[dict]) -> pd.DataFrame:
    rows = []
    for row in results:
        rows.append(
            {
                "Claim ID": row.get("claim_id"),
                "Metric": row.get("metric"),
                "Period": row.get("period"),
                "Basis": row.get("value_basis") or (row.get("provenance_check") or {}).get("claim_value_basis") or "—",
                "Claimed": fmt_claim_value(row.get("claimed_value"), row.get("unit") or ""),
                "Verified": fmt_claim_value(row.get("verified_value"), row.get("unit") or ""),
                "Status": row.get("status"),
                "Mode": row.get("verification_mode") or "generation",
                "Temporal OK": "Yes" if (row.get("temporal_check") or {}).get("passed") else "No",
                "Source": row.get("source"),
                "PDF page": row.get("pdf_page"),
                "Evidence IDs": ", ".join(row.get("evidence_ids") or []),
                "Reason": row.get("reason"),
            }
        )
    return pd.DataFrame(rows)


def unresolved_rows(results: list[dict]) -> list[dict]:
    """Contradicted and Unverifiable rows that must remain visible."""
    out = []
    for row in results or []:
        if row.get("status") in {"Contradicted", "Unverifiable"}:
            out.append(
                {
                    "Claim ID": row.get("claim_id"),
                    "Metric": row.get("metric"),
                    "Period": row.get("period"),
                    "Basis": row.get("value_basis") or "—",
                    "Status": row.get("status"),
                    "Mode": row.get("verification_mode") or "—",
                    "Reason": row.get("reason"),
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
                "Period": diff.get("period"),
                "Metric": diff.get("metric"),
                "Generation (restated)": diff.get("generation_value"),
                "Reference (original)": diff.get("reference_value"),
                "Delta": diff.get("delta"),
                "Status": diff.get("status"),
            }
        )
    return rows


def financial_data_frames(cleaned: dict, metrics: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    fact_rows = []
    for record in cleaned.get("records") or []:
        fact_rows.append(
            {
                "Evidence ID": record.get("evidence_id"),
                "Metric": record.get("metric"),
                "Period": record.get("period"),
                "Value": fmt_cleaned_value(record.get("value"), record.get("unit") or ""),
                "Unit": record.get("unit"),
                "Source": record.get("source"),
                "PDF page": record.get("pdf_page"),
            }
        )
    metric_rows = []
    for period, block in (metrics.get("metrics_by_period") or {}).items():
        for name, payload in (block or {}).items():
            metric_rows.append(
                {
                    "Metric": name,
                    "Period": period,
                    "Rounded": payload.get("rounded"),
                    "Full precision": payload.get("value"),
                    "Unit": payload.get("unit"),
                    "Formula": payload.get("formula"),
                    "Inputs": ", ".join(payload.get("inputs") or []),
                }
            )
    return pd.DataFrame(fact_rows), pd.DataFrame(metric_rows)
