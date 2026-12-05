"""Mid-2 Financial Report Auditing views.

Reads completed Mid-2 JSON/TXT outputs from FinSight Final iteration.
Does not re-run or duplicate Mid-2 pipeline logic.
"""
from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from typing import Any

import pandas as pd
import streamlit as st

from app import mid2_paths as paths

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

MID2_NAV = [
    "Dashboard",
    "Generated Report",
    "Claim Extraction",
    "Evidence Lookup",
    "Verification Results",
]


@lru_cache(maxsize=1)
def _load_bundle() -> dict[str, Any]:
    cleaned = json.loads(paths.CLEAN_JSON.read_text(encoding="utf-8"))
    metrics = json.loads(paths.METRICS_JSON.read_text(encoding="utf-8"))
    claims_doc = json.loads(paths.CLAIMS_JSON.read_text(encoding="utf-8"))
    verification = json.loads(paths.VERIFY_JSON.read_text(encoding="utf-8"))
    report_meta = (
        json.loads(paths.REPORT_JSON.read_text(encoding="utf-8"))
        if paths.REPORT_JSON.exists()
        else {}
    )
    report_text = paths.REPORT_TXT.read_text(encoding="utf-8")
    return {
        "cleaned": cleaned,
        "metrics": metrics,
        "claims_doc": claims_doc,
        "verification": verification,
        "report_meta": report_meta,
        "report_text": report_text,
    }


def _fmt(value: Any, unit: str) -> str:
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
        return f"PKR {number / 1_000_000_000:.2f}B"
    return f"{number}"


def _style_status(val: str) -> str:
    color = STATUS_COLORS.get(val)
    return f"color: {color}; font-weight: 600" if color else ""


def _status_by_evidence(results: list[dict]) -> dict[str, str]:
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


def _highlight_report(report_text: str, evidence_status: dict[str, str]) -> str:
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

    return re.sub(r"\[([A-Z0-9-]+)\]", repl, escaped).replace("\n", "<br>")


def _evidence_index(cleaned: dict, metrics: dict) -> dict[str, dict]:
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
        for name, payload in (block or {}).items():
            eid = f"{entity}-{period}-{name}"
            index[eid] = {
                "kind": "computed_metric",
                "evidence_id": eid,
                "metric": name,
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


def _page_dashboard(bundle: dict) -> None:
    summary = bundle["verification"].get("summary") or {}
    headline = bundle["metrics"].get("headline_fy2025") or {}
    total = int(summary.get("total_claims") or 1)
    supported = int(summary.get("supported") or 0)
    trust = round(100.0 * supported / total, 1)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trust score", f"{trust}%")
    c2.metric("Supported", summary.get("supported", 0))
    c3.metric("Contradicted", summary.get("contradicted", 0))
    c4.metric("Unverifiable", summary.get("unverifiable", 0))

    st.markdown("#### Systems Limited · FY2025 headline metrics")
    cols = st.columns(5)
    cols[0].metric("Revenue growth", f"{headline.get('RevenueGrowth', '—')}%")
    cols[1].metric("Gross margin", f"{headline.get('GrossProfitMargin', '—')}%")
    cols[2].metric("Net margin", f"{headline.get('NetProfitMargin', '—')}%")
    cols[3].metric("Debt-to-equity", f"{headline.get('DebtToEquity', '—')}x")
    cols[4].metric("Current ratio", f"{headline.get('CurrentRatio', '—')}x")
    st.caption("Loaded from completed Mid-2 pipeline outputs (read-only).")


def _page_report(bundle: dict) -> None:
    results = bundle["verification"].get("results") or []
    evidence_status = _status_by_evidence(results)
    mode = bundle["report_meta"].get("generation_mode", "template")
    st.caption(f"Generated report · mode **{mode}** · `{paths.REPORT_TXT.name}`")
    highlighted = _highlight_report(bundle["report_text"], evidence_status)
    st.markdown(
        f'<div style="background:#fbfaf7;border:1px solid #e6e1d6;border-radius:8px;'
        f'padding:1.1rem 1.25rem;line-height:1.55;">{highlighted}</div>',
        unsafe_allow_html=True,
    )
    st.caption("Evidence IDs colored by verification status")
    with st.expander("Raw report text"):
        st.text(bundle["report_text"])


def _page_claims(bundle: dict) -> None:
    claims = bundle["claims_doc"].get("claims") or []
    results = bundle["verification"].get("results") or []
    status_by_claim = {r.get("claim_id"): r for r in results}
    st.caption(f"{len(claims)} extracted claims · `{paths.CLAIMS_JSON.name}`")

    rows = []
    for claim in claims:
        cid = claim.get("claim_id")
        status = (status_by_claim.get(cid) or {}).get("status", "—")
        rows.append(
            {
                "Claim ID": cid,
                "Metric": claim.get("metric"),
                "Claimed": _fmt(claim.get("claimed_value"), claim.get("unit") or ""),
                "Period": claim.get("period"),
                "Compare": claim.get("comparison_period") or "—",
                "Evidence ID": claim.get("evidence_id"),
                "Status": status,
            }
        )
    st.dataframe(
        pd.DataFrame(rows).style.map(_style_status, subset=["Status"]),
        use_container_width=True,
        hide_index=True,
    )
    selected = st.selectbox("Inspect claim sentence", [c.get("claim_id") for c in claims])
    claim = next(c for c in claims if c.get("claim_id") == selected)
    st.info(claim.get("sentence") or "")


def _page_evidence(bundle: dict) -> None:
    claims = bundle["claims_doc"].get("claims") or []
    results = bundle["verification"].get("results") or []
    index = _evidence_index(bundle["cleaned"], bundle["metrics"])

    all_eids: list[str] = []
    for claim in claims:
        eid = claim.get("evidence_id")
        if eid and eid not in all_eids:
            all_eids.append(eid)
    for row in results:
        for eid in row.get("evidence_ids") or []:
            if eid not in all_eids:
                all_eids.append(eid)

    selected = st.selectbox("Evidence ID", all_eids)
    evidence = index.get(selected)
    left, right = st.columns([1.2, 1])
    with left:
        if evidence is None:
            st.warning("No evidence record found for this ID.")
        else:
            st.markdown(f"**{selected}**")
            st.write(evidence)
    with right:
        linked = [
            {
                "Claim ID": r.get("claim_id"),
                "Status": r.get("status"),
                "Claimed": _fmt(r.get("claimed_value"), r.get("unit") or ""),
                "Verified": _fmt(r.get("verified_value"), r.get("unit") or ""),
                "Temporal OK": "Yes" if (r.get("temporal_check") or {}).get("passed") else "No",
            }
            for r in results
            if selected in (r.get("evidence_ids") or [])
        ]
        st.markdown("**Claims using this evidence**")
        if linked:
            st.dataframe(pd.DataFrame(linked), use_container_width=True, hide_index=True)
        else:
            st.write("No verification rows cite this evidence ID.")


def _page_verification(bundle: dict) -> None:
    summary = bundle["verification"].get("summary") or {}
    results = bundle["verification"].get("results") or []
    total = int(summary.get("total_claims") or len(results) or 1)
    supported = int(summary.get("supported") or 0)
    trust = round(100.0 * supported / total, 1)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trust score", f"{trust}%")
    c2.metric("Supported", summary.get("supported", 0))
    c3.metric("Contradicted", summary.get("contradicted", 0))
    c4.metric("Unverifiable", summary.get("unverifiable", 0))

    rows = []
    for row in results:
        temporal = row.get("temporal_check") or {}
        rows.append(
            {
                "Claim ID": row.get("claim_id"),
                "Metric": row.get("metric"),
                "Period": row.get("period"),
                "Claimed": _fmt(row.get("claimed_value"), row.get("unit") or ""),
                "Verified": _fmt(row.get("verified_value"), row.get("unit") or ""),
                "Status": row.get("status"),
                "Temporal OK": "Yes" if temporal.get("passed") else "No",
                "Source": row.get("source"),
                "PDF page": row.get("pdf_page"),
                "Evidence IDs": ", ".join(row.get("evidence_ids") or []),
                "Reason": row.get("reason"),
            }
        )
    st.dataframe(
        pd.DataFrame(rows).style.map(_style_status, subset=["Status"]),
        use_container_width=True,
        hide_index=True,
        height=420,
    )

    detail_id = st.selectbox("Verification detail", [r.get("claim_id") for r in results])
    detail = next(r for r in results if r.get("claim_id") == detail_id)
    temporal = detail.get("temporal_check") or {}
    if temporal.get("passed"):
        st.success("Temporal check passed for this claim.")
    else:
        st.warning("Temporal check issues: " + "; ".join(temporal.get("issues") or ["flagged"]))
    st.json(detail)


def render() -> None:
    """Render Mid-2 section with its own navigation/layout."""
    st.title("FinSight Mid-2 — Financial Report Auditing")
    st.caption("Systems Limited (SYS) · FY2025 vs FY2024 · PKR consolidated")

    if not paths.available():
        st.error(
            "Mid-2 outputs not found under `FinSight Final iteration/data`. "
            "Missing: " + ", ".join(paths.missing())
        )
        st.stop()

    with st.sidebar:
        st.markdown("---")
        st.markdown("### Mid-2 Navigation")
        page = st.radio("Go to", MID2_NAV, index=0, key="mid2_nav")
        st.caption("Company: Systems Limited (SYS)")
        st.caption("Read-only Mid-2 pipeline outputs")

    bundle = _load_bundle()

    if page == "Dashboard":
        st.subheader("Dashboard")
        _page_dashboard(bundle)
    elif page == "Generated Report":
        st.subheader("Generated Report")
        _page_report(bundle)
    elif page == "Claim Extraction":
        st.subheader("Claim Extraction")
        _page_claims(bundle)
    elif page == "Evidence Lookup":
        st.subheader("Evidence Lookup")
        _page_evidence(bundle)
    else:
        st.subheader("Verification Results")
        _page_verification(bundle)
