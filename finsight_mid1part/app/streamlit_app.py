"""FinSight unified UI: Mid-1 original application + Mid-2 auditing section.

Run:  streamlit run app/streamlit_app.py

Mid-1 UI below is preserved exactly. A sidebar mode selector chooses Mid-1 or Mid-2.
"""
import html, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st
from src.pipeline import build_store
from src.writer import generate_report
from src.verify import decision_verdict, verify_report
from src.demo_tools import inject_numeric_error, inject_temporal_error
from src.ingest import CIKS
from src import finqa, llm

from app import mid2_views

st.set_page_config(page_title="FinSight", layout="wide")

# ---------------------------------------------------------------------------
# Mode selector (only structural addition for unified app)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### FinSight Mode")
    app_mode = st.radio(
        "Select iteration",
        [
            "Mid-1 – Original Application",
            "Mid-2 – Financial Report Auditing",
        ],
        index=0,
        key="finsight_app_mode",
    )
    st.markdown("---")

if app_mode.startswith("Mid-2"):
    mid2_views.render()
    st.stop()

# ===========================================================================
# Mid-1 – Original Application (preserved UI / widgets / functionality)
# ===========================================================================
st.title("FinSight - verified financial reports")
st.caption("Fluent is not the same as reliable: every claim is checked against evidence, numbers and time.")

SOURCE_LABELS = {
    "finqa": "FinQA dataset (real tables)",
    "sample": "Sample SEC-style fixture (full 5 metrics)",
    "sec": "SEC EDGAR (cached)",
}

with st.sidebar:
    source = st.radio(
        "Data source",
        ["finqa", "sample", "sec"],
        format_func=lambda s: SOURCE_LABELS[s],
        help="FinQA = your dataset/ folder. It usually covers income-statement lines only.",
    )
    sample_dir = pathlib.Path(__file__).resolve().parent.parent / "data" / "sample"
    if source == "sec":
        companies = sorted(CIKS)
    elif source == "finqa":
        try:
            companies = finqa.list_finqa_companies()
        except Exception as e:
            st.error(f"Could not read FinQA dataset: {e}")
            st.stop()
        if "AAPL" in companies:
            companies = ["AAPL"] + [c for c in companies if c != "AAPL"]
    else:
        companies = sorted(
            path.name.split("_", 1)[0] for path in sample_dir.glob("*_companyfacts.json")
        )
    if not companies:
        st.error("No companies available for this source.")
        st.stop()
    ticker = st.selectbox("Company", companies)
    use_llm = st.checkbox("Use LLM writer", value=llm.available(), disabled=not llm.available(),
                          help="Needs ANTHROPIC_API_KEY. Otherwise a template writer is used.")

if source == "finqa":
    st.info(
        "Using **FinQA** from `dataset/`. Tables are real report excerpts, but they rarely include "
        "full balance-sheet lines — so Mid-1 often gets **Revenue growth** and **Gross margin** only. "
        "Switch to **Sample** for the full five-metric demo (including debt-to-equity and current ratio)."
    )

try:
    store, check = build_store(ticker, source)
except Exception as e:
    st.error(f"Data pipeline failed: {e}")
    st.stop()

periods = [p for p in store.periods(ticker, "Revenue") if p.startswith("FY")]
if not periods:
    st.error("No annual revenue periods found for this company/source.")
    st.stop()
period = st.sidebar.selectbox("Reporting period", periods, index=len(periods) - 1)
for w in check["warnings"]:
    st.sidebar.warning(w)

METRIC_SPECS = (
    ("Revenue", "Revenue", "money"),
    ("RevenueGrowth", "Revenue growth", "percent"),
    ("GrossMargin", "Gross profit margin", "percent"),
    ("NetMargin", "Net profit margin", "percent"),
    ("DebtToEquity", "Debt-to-equity", "ratio"),
    ("CurrentRatio", "Current ratio", "ratio"),
    ("EPS", "EPS (basic)", "eps"),
    ("NetIncome", "Net income", "money"),
)

def _fmt_metric(fact, kind):
    if fact is None:
        return "—"
    v = fact.value
    if kind == "percent":
        return f"{v:.2f}%"
    if kind == "ratio":
        return f"{v:.2f}x"
    if kind == "eps":
        return f"${v:.2f}"
    if kind == "money":
        return f"${v / 1000:.2f}B" if abs(v) >= 1000 else f"${v:,.1f}M"
    return f"{v}"

st.markdown(f"#### Financial metrics · {ticker} · {period}")
st.caption("Computed in Python from cleaned facts (LLM does not calculate these).")
cols = st.columns(4)
for i, (key, label, kind) in enumerate(METRIC_SPECS):
    fact = store.get(ticker, key, period)
    cols[i % 4].metric(label, _fmt_metric(fact, kind), help=fact.id if fact else "Not available in this source")

available = [label for key, label, _ in METRIC_SPECS if store.get(ticker, key, period)]
missing = [label for key, label, _ in METRIC_SPECS if not store.get(ticker, key, period)]
st.sidebar.markdown("**Metrics available**")
st.sidebar.write(", ".join(available) if available else "none")
if missing:
    st.sidebar.caption("Missing: " + ", ".join(missing))


def generate():
    st.session_state["report"], st.session_state["mode"] = generate_report(store, ticker, period, use_llm)
    st.session_state["source"] = source
    st.session_state["ticker"] = ticker
    st.session_state["period"] = period

def break_numeric():
    st.session_state["report"] = inject_numeric_error(st.session_state["report"], "RevenueGrowth", "18.0%")

def break_temporal():
    st.session_state["report"] = inject_temporal_error(st.session_state["report"], store, ticker)

# Reset report if controls changed
if st.session_state.get("source") != source or st.session_state.get("ticker") != ticker:
    st.session_state.pop("report", None)

c1, c2, c3, _ = st.columns([1, 1.3, 1.3, 3])
c1.button("Generate report", type="primary", on_click=generate)
has = bool(st.session_state.get("report"))
c2.button("Inject wrong number", on_click=break_numeric, disabled=not has)
has_quarter = any(p.startswith("Q") for p in store.periods(ticker, "Revenue"))
c3.button("Swap Q3 for annual", on_click=break_temporal, disabled=not (has and has_quarter))

if not has:
    st.info("Pick a company and period, then click Generate report.")
    st.stop()

st.caption(f"Writer mode: {st.session_state.get('mode', 'edited')} · source={source}. Edit text below; it is re-verified live.")
st.text_area("Report (editable)", key="report", height=220)
ver = verify_report(st.session_state["report"], store, ticker)

# --- highlighted report -------------------------------------------------
text, out, pos = st.session_state["report"], [], 0
for r in sorted(ver.results, key=lambda r: r.claim.start):
    c = r.claim
    colour = "#f8b4b4" if (r.verdict == "Contradicted" or r.temporal_flag) else "#b7ebc6" if r.verdict == "Supported" else "#e5e7eb"
    out.append(html.escape(text[pos:c.start]))
    out.append(f'<mark style="background:{colour};color:#111;padding:1px 4px;border-radius:4px" '
               f'title="{html.escape(r.verdict)}">{html.escape(text[c.start:c.end])}</mark>')
    pos = c.end
out.append(html.escape(text[pos:]))
st.markdown("#### Verified report")
st.markdown('<div style="line-height:1.8;white-space:pre-wrap;color:inherit">' + "".join(out) + "</div>", unsafe_allow_html=True)
st.caption("green = supported · red = contradicted / temporal error · grey = unverifiable")

decision = decision_verdict(ver, ticker)
st.markdown("### Overall verdict")
st.markdown(f"## `{decision['action']}`")
if decision["level"] == "good":
    st.success(f"**{decision['headline']}**\n\n{decision['detail']}")
elif decision["level"] == "bad":
    st.error(f"**{decision['headline']}**\n\n{decision['detail']}")
else:
    st.warning(f"**{decision['headline']}**\n\n{decision['detail']}")
st.caption("Rule-based report verdict from Python — not investment advice.")

m1, m2, m3, m4 = st.columns(4)
m1.metric(
    "Claim support rate",
    "n/a" if ver.trust_score is None else f"{ver.trust_score}%",
    help="Supported / all claims checked × 100. Contradictions and unverifiable claims stay visible below.",
)
m2.metric("Supported", ver.counts["Supported"])
m3.metric("Contradicted", ver.counts["Contradicted"])
m4.metric("Unverifiable", ver.counts["Unverifiable"])

st.markdown("#### Verification table")
st.dataframe(pd.DataFrame([{
    "Claim": r.claim.text, "Entity": r.claim.entity, "Metric": r.claim.metric,
    "Period": r.claim.period, "Verdict": r.verdict,
    "Evidence says": None if r.expected is None else round(r.expected, 3),
    "Evidence ID": r.evidence_id, "Temporal flag": r.temporal_flag, "Issues": "; ".join(r.issues)}
    for r in ver.results]), width="stretch", hide_index=True)

with st.expander("Evidence store (every fact has an ID)"):
    st.dataframe(pd.DataFrame([{"id": f.id, "value": f.value, "unit": f.unit, "period": f.period,
                                "source": f.source} for f in store.all() if f.entity == ticker]),
                 width="stretch", hide_index=True)
