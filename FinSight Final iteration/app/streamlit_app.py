"""LEGACY FinSight Mid-2 UI: SYS-only reference interface (Streamlit).

This interface reads only the curated Systems Limited (SYS) FY2025 reference outputs through
``mid2_data.py``. It does not support other companies. The primary, multi-company Mid-2
interface is the Flask page ``/mid2`` (``python app.py`` at the repository root, port 5000),
which serves every eligible company-year in the eligibility registry. This file is kept for
the existing SYS reference workflow and tests.

Run:
    cd "FinSight Final iteration"
    streamlit run app/streamlit_app.py --server.port 8502

Mid-1 remains unchanged in finsight_mid1part (port 8501).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import mid2_data as data

st.set_page_config(page_title="FinSight Mid-2 (legacy, SYS only)", layout="wide")

NAV = [
    "Dashboard",
    "Financial Data",
    "Generated Report",
    "Claim Extraction",
    "Evidence Verification",
    "Verification Results",
    "External Report Audit",
]

STATUS_COLORS = data.STATUS_COLORS


def _style_status(val: str) -> str:
    color = STATUS_COLORS.get(val)
    return f"color: {color}; font-weight: 600" if color else ""


def page_dashboard() -> None:
    st.subheader("Dashboard")
    st.caption("Mid-2 · Systems Limited pipeline + external report auditing")
    if not data.available():
        st.error("Missing Mid-2 outputs: " + ", ".join(data.missing_files()))
        return
    bundle = data.load_bundle()
    gen_summary = bundle["verification"].get("summary") or {}
    indep = bundle.get("independent_verification")
    indep_summary = (indep or {}).get("summary") or {}
    headline = bundle["metrics"].get("headline_fy2025") or {}

    st.markdown("#### Verification regimes (not interchangeable)")
    st.caption(
        "Supported means supported under the regime shown. "
        "Generation-store verification is closed-loop with the report evidence — not independent validation."
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**Generation-store verification**")
        total = int(gen_summary.get("total_claims") or 1)
        supported = int(gen_summary.get("supported") or 0)
        st.metric("Supported rate", f"{round(100.0 * supported / total, 1)}%")
        g1, g2, g3 = st.columns(3)
        g1.metric("Supported", gen_summary.get("supported", 0))
        g2.metric("Contradicted", gen_summary.get("contradicted", 0))
        g3.metric("Unverifiable", gen_summary.get("unverifiable", 0))
    with right:
        st.markdown("**Independent-reference verification**")
        if not bundle.get("independent_verification_available"):
            st.warning(
                "Independent verification artifact is unavailable. "
                "Generation-only results are shown on the left and are not independent validation."
            )
        else:
            itotal = int(indep_summary.get("total_claims") or 1)
            isupported = int(indep_summary.get("supported") or 0)
            st.metric("Supported rate", f"{round(100.0 * isupported / itotal, 1)}%")
            i1, i2, i3 = st.columns(3)
            i1.metric("Supported", indep_summary.get("supported", 0))
            i2.metric("Contradicted", indep_summary.get("contradicted", 0))
            i3.metric("Unverifiable", indep_summary.get("unverifiable", 0))
            regime = (indep or {}).get("verification_regime") or {}
            if regime.get("independence_summary"):
                st.caption(regime["independence_summary"].get("note") or "")

    st.markdown("#### FY2025 headline metrics")
    m = st.columns(5)
    m[0].metric("Revenue growth", f"{headline.get('RevenueGrowth', '—')}%")
    m[1].metric("Gross margin", f"{headline.get('GrossProfitMargin', '—')}%")
    m[2].metric("Net margin", f"{headline.get('NetProfitMargin', '—')}%")
    m[3].metric("Debt-to-equity", f"{headline.get('DebtToEquity', '—')}x")
    m[4].metric("Current ratio", f"{headline.get('CurrentRatio', '—')}x")

    st.info("Mid-1 live demo is separate: run `streamlit run app/streamlit_app.py` inside `finsight_mid1part` (port 8501).")
    with st.expander("Mid-2 output paths"):
        st.json(bundle["paths"])


def page_financial_data() -> None:
    st.subheader("Financial Data")
    bundle = data.load_bundle()
    cleaned, metrics = bundle["cleaned"], bundle["metrics"]
    headline = metrics.get("headline_fy2025") or {}
    st.caption(f"{cleaned.get('currency')} · {cleaned.get('basis')} · annual · SYS")
    cols = st.columns(5)
    cols[0].metric("Revenue growth", f"{headline.get('RevenueGrowth', '—')}%")
    cols[1].metric("Gross margin", f"{headline.get('GrossProfitMargin', '—')}%")
    cols[2].metric("Net margin", f"{headline.get('NetProfitMargin', '—')}%")
    cols[3].metric("Debt-to-equity", f"{headline.get('DebtToEquity', '—')}x")
    cols[4].metric("Current ratio", f"{headline.get('CurrentRatio', '—')}x")
    facts_df, metrics_df = data.financial_data_frames(cleaned, metrics)
    st.markdown("##### Cleaned source facts")
    st.dataframe(facts_df, use_container_width=True, hide_index=True)
    st.markdown("##### Computed metrics")
    st.dataframe(metrics_df, use_container_width=True, hide_index=True)


def page_generated_report() -> None:
    st.subheader("Generated Report")
    bundle = data.load_bundle()
    results = bundle["verification"].get("results") or []
    evidence_status = data.status_by_evidence(results)
    mode = bundle["report_meta"].get("generation_mode", "template")
    st.caption(f"Saved Mid-2 report · mode **{mode}**")
    highlighted = data.highlight_report(bundle["report_text"], evidence_status)
    st.markdown(
        f'<div style="background:#fbfaf7;border:1px solid #e6e1d6;border-radius:8px;'
        f'padding:1.1rem 1.25rem;line-height:1.55;">{highlighted}</div>',
        unsafe_allow_html=True,
    )
    with st.expander("Raw report text"):
        st.text(bundle["report_text"])


def page_claims() -> None:
    st.subheader("Claim Extraction")
    bundle = data.load_bundle()
    claims = bundle["claims_doc"].get("claims") or []
    results = bundle["verification"].get("results") or []
    status_by_claim = {r["claim_id"]: r for r in results}
    st.caption(f"{len(claims)} claims · regex extraction")
    df = data.claims_dataframe(claims, status_by_claim)
    st.dataframe(df.style.map(_style_status, subset=["Status"]), use_container_width=True, hide_index=True)
    selected = st.selectbox("Inspect claim", [c.get("claim_id") for c in claims])
    claim = next(c for c in claims if c.get("claim_id") == selected)
    st.info(claim.get("sentence") or "")
    st.json(
        {
            "claim_id": claim.get("claim_id"),
            "metric": claim.get("metric"),
            "claimed_value": claim.get("claimed_value"),
            "unit": claim.get("unit"),
            "period": claim.get("period"),
            "comparison_period": claim.get("comparison_period"),
            "evidence_id": claim.get("evidence_id"),
        }
    )


def page_evidence() -> None:
    st.subheader("Evidence Verification")
    bundle = data.load_bundle()
    claims = bundle["claims_doc"].get("claims") or []
    results = bundle["verification"].get("results") or []
    index = data.build_evidence_index(bundle["cleaned"], bundle["metrics"])
    all_eids = []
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
        if not evidence:
            st.warning("Evidence not found")
        else:
            st.write(evidence)
    with right:
        linked = [
            {
                "Claim ID": r.get("claim_id"),
                "Status": r.get("status"),
                "Claimed": data.fmt_claim_value(r.get("claimed_value"), r.get("unit") or ""),
                "Verified": data.fmt_claim_value(r.get("verified_value"), r.get("unit") or ""),
            }
            for r in results
            if selected in (r.get("evidence_ids") or [])
        ]
        st.markdown("**Claims using this evidence**")
        if linked:
            st.dataframe(pd.DataFrame(linked), use_container_width=True, hide_index=True)


def page_verification() -> None:
    st.subheader("Verification Results")
    bundle = data.load_bundle()
    gen = bundle["verification"]
    indep = bundle.get("independent_verification")
    gen_results = gen.get("results") or []
    gen_summary = gen.get("summary") or {}

    st.info(
        "This page shows **both** verification regimes. "
        "Generation-store Supported does **not** mean independent validation. "
        "Unresolved Contradicted / Unverifiable rows remain visible below."
    )

    st.markdown("### Independent-reference verification (primary research view)")
    if not bundle.get("independent_verification_available") or indep is None:
        st.error(
            "Independent verification is unavailable "
            f"(`{data.INDEPENDENT_VERIFY_JSON.name}` missing). "
            "Do not treat generation-store results as independent."
        )
    else:
        isum = indep.get("summary") or {}
        regime = indep.get("verification_regime") or {}
        i1, i2, i3, i4 = st.columns(4)
        itotal = max(int(isum.get("total_claims") or 1), 1)
        i1.metric("Independent Supported rate", f"{round(100.0 * int(isum.get('supported') or 0) / itotal, 1)}%")
        i2.metric("Supported", isum.get("supported", 0))
        i3.metric("Contradicted", isum.get("contradicted", 0))
        i4.metric("Unverifiable", isum.get("unverifiable", 0))
        if regime.get("independence_summary"):
            st.caption(regime["independence_summary"].get("note") or "")
        with st.expander("Verification regime / independence limitations", expanded=True):
            st.json(
                {
                    "reference_role": regime.get("reference_role"),
                    "independence_summary": regime.get("independence_summary"),
                    "closed_loop": regime.get("closed_loop"),
                    "note": indep.get("note"),
                }
            )
        idf = data.verification_dataframe(indep.get("results") or [])
        st.dataframe(
            idf.style.map(_style_status, subset=["Status"]),
            use_container_width=True,
            hide_index=True,
            height=360,
        )
        unresolved = data.unresolved_rows(indep.get("results") or [])
        st.markdown("#### Unresolved contradictions / unverifiable (independent)")
        if unresolved:
            st.dataframe(pd.DataFrame(unresolved), use_container_width=True, hide_index=True)
        else:
            st.success("No unresolved Contradicted/Unverifiable rows under independent verification.")

        diffs = data.restatement_diff_rows(bundle.get("reference"))
        if not diffs:
            diffs = data.restatement_diff_rows(
                {"cross_source_differences_vs_generation": regime.get("cross_source_differences") or []}
            )
        st.markdown("#### Original vs restated FY2024 differences")
        if diffs:
            st.dataframe(pd.DataFrame(diffs), use_container_width=True, hide_index=True)
        else:
            st.caption("No cross-source restatement differences recorded.")

        detail_id = st.selectbox(
            "Independent claim detail",
            [r.get("claim_id") for r in (indep.get("results") or [])],
            key="indep_detail",
        )
        detail = next(r for r in indep["results"] if r.get("claim_id") == detail_id)
        st.json(detail)

    st.markdown("---")
    st.markdown("### Generation-store verification (closed-loop)")
    st.caption(
        "Uses the same cleaned/metrics store that produced the report. "
        "Useful for regression continuity; not an independent check."
    )
    total = max(int(gen_summary.get("total_claims") or 1), 1)
    supported = int(gen_summary.get("supported") or 0)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Generation Supported rate", f"{round(100.0 * supported / total, 1)}%")
    c2.metric("Supported", gen_summary.get("supported", 0))
    c3.metric("Contradicted", gen_summary.get("contradicted", 0))
    c4.metric("Unverifiable", gen_summary.get("unverifiable", 0))
    df = data.verification_dataframe(gen_results)
    st.dataframe(df.style.map(_style_status, subset=["Status"]), use_container_width=True, hide_index=True, height=320)
    gen_unresolved = data.unresolved_rows(gen_results)
    if gen_unresolved:
        st.markdown("#### Unresolved under generation store")
        st.dataframe(pd.DataFrame(gen_unresolved), use_container_width=True, hide_index=True)
    detail_gen = st.selectbox(
        "Generation claim detail",
        [r.get("claim_id") for r in gen_results],
        key="gen_detail",
    )
    detail = next(r for r in gen_results if r.get("claim_id") == detail_gen)
    temporal = detail.get("temporal_check") or {}
    if temporal.get("passed"):
        st.success("Temporal check passed")
    else:
        st.warning("Temporal issues: " + "; ".join(temporal.get("issues") or ["flagged"]))
    st.json(detail)


def page_external_audit() -> None:
    st.subheader("External Report Audit")
    st.caption("Upload an external PDF and verify claims against official SYS evidence.")
    try:
        from external_audit.evidence import list_supported_entities
        from external_audit.pipeline import (
            audit_report_bytes,
            audit_report_file,
            audit_text,
            save_audit_result,
        )
    except Exception as exc:
        st.error(f"Could not import external_audit: {exc}")
        return

    supported = list_supported_entities()
    st.write(f"Local evidence companies: **{', '.join(supported) or 'none'}**")
    sample_dir = ROOT / "data" / "reports"
    sample_pdfs = sorted(sample_dir.glob("*.pdf")) if sample_dir.exists() else []

    mode = st.radio(
        "Input mode",
        ["Upload PDF", "Use local sample filing", "Demo narrative (SYS FY2025)"],
        horizontal=True,
    )
    entity_hint = st.selectbox("Entity hint", ["(auto-detect)", *supported])
    entity_val = None if entity_hint == "(auto-detect)" else entity_hint
    period_hint = st.text_input("Period hint", placeholder="FY2025")
    period_val = period_hint.strip() or None

    result = None
    if mode == "Upload PDF":
        uploaded = st.file_uploader("External PDF", type=["pdf"])
        if uploaded and st.button("Audit uploaded report", type="primary"):
            with st.spinner("Auditing..."):
                result = audit_report_bytes(
                    uploaded.getvalue(),
                    filename=uploaded.name,
                    entity_hint=entity_val,
                    period_hint=period_val,
                    save=True,
                )
    elif mode == "Use local sample filing":
        if not sample_pdfs:
            st.warning("No sample PDFs found")
            return
        choice = st.selectbox("Sample filing", [p.name for p in sample_pdfs])
        if st.button("Audit sample filing", type="primary"):
            with st.spinner("Auditing..."):
                result = audit_report_file(
                    sample_dir / choice,
                    entity_hint=entity_val,
                    period_hint=period_val,
                    save=True,
                )
    else:
        demo = (
            "Systems Limited reported consolidated revenue of PKR 80.4 billion in FY2025, "
            "compared with PKR 67.5 billion in FY2024. "
            "Revenue growth in FY2025 versus FY2024 was 19.15%. "
            "Gross profit margin was 27.88% in FY2025. Net profit margin was 13.73% in FY2025. "
            "The debt-to-equity ratio was 0.55x in FY2025 and the current ratio was 2.68x in FY2025."
        )
        st.text_area("Demo narrative", value=demo, height=130, disabled=True)
        if st.button("Audit demo narrative", type="primary"):
            with st.spinner("Auditing..."):
                result = audit_text(
                    demo,
                    source_name="demo_external_narrative.txt",
                    entity_hint=entity_val or "SYS",
                    period_hint=period_val or "FY2025",
                )
                if result.get("ok"):
                    result["output_path"] = str(
                        save_audit_result(result, source_stem="demo_external_narrative")
                    )

    if result is None:
        st.info("Choose an input and run the audit.")
        return
    if not result.get("ok"):
        st.error(result.get("error") or "Audit failed")
        st.json(result.get("detection") or {})
        return

    summary = (result.get("verification") or {}).get("summary") or {}
    company = ((result.get("detection") or {}).get("company") or {})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Company", company.get("entity") or "—")
    c2.metric("Period", result.get("primary_period") or "—")
    c3.metric("Claims", summary.get("total_claims", 0))
    c4.metric("Trust score", f"{result.get('trust_score')}%" if result.get("trust_score") is not None else "n/a")

    s1, s2, s3 = st.columns(3)
    s1.metric("Supported", summary.get("supported", 0))
    s2.metric("Contradicted", summary.get("contradicted", 0))
    s3.metric("Unverifiable", summary.get("unverifiable", 0))

    rows = []
    for row in (result.get("verification") or {}).get("results") or []:
        rows.append(
            {
                "Claim ID": row.get("claim_id"),
                "Metric": row.get("metric"),
                "Period": row.get("period"),
                "Claimed": row.get("claimed_value"),
                "Unit": row.get("unit"),
                "Verified": row.get("verified_value"),
                "Status": row.get("status"),
                "Evidence": ", ".join(row.get("evidence_ids") or []),
                "Reason": row.get("reason"),
            }
        )
    if rows:
        st.dataframe(
            pd.DataFrame(rows).style.map(_style_status, subset=["Status"]),
            use_container_width=True,
            hide_index=True,
            height=420,
        )
    if result.get("output_path"):
        st.caption(f"Saved: `{result['output_path']}`")


def main() -> None:
    st.title("FinSight Mid-2 — legacy SYS-only reference interface")
    st.caption("Systems Limited auditing pipeline · separate from Mid-1 live demo")
    st.warning(
        "Legacy interface: this Streamlit app shows the Systems Limited (SYS) FY2025 reference "
        "report only. For all eligible companies use the Flask Mid-2 interface at "
        "http://127.0.0.1:5000/mid2 (run `python app.py` from the repository root)."
    )

    with st.sidebar:
        st.markdown("### Mid-2 Navigation")
        page = st.radio("Go to", NAV, index=0)
        st.markdown("---")
        st.caption("Company: Systems Limited (SYS)")
        st.caption("Currency: PKR · consolidated · annual")
        if data.available():
            bundle = data.load_bundle()
            summary = bundle["verification"].get("summary") or {}
            total = int(summary.get("total_claims") or 1)
            supported = int(summary.get("supported") or 0)
            st.metric("Trust score", f"{round(100.0 * supported / total, 1)}%")
        st.markdown("---")
        st.markdown("**Open Mid-1 (original UI)**")
        st.code("cd finsight_mid1part\nstreamlit run app/streamlit_app.py --server.port 8501")

    if not data.available() and page != "External Report Audit":
        st.error("Mid-2 outputs missing: " + ", ".join(data.missing_files()))
        st.stop()

    if page == "Dashboard":
        page_dashboard()
    elif page == "Financial Data":
        page_financial_data()
    elif page == "Generated Report":
        page_generated_report()
    elif page == "Claim Extraction":
        page_claims()
    elif page == "Evidence Verification":
        page_evidence()
    elif page == "Verification Results":
        page_verification()
    else:
        page_external_audit()


if __name__ == "__main__":
    main()
