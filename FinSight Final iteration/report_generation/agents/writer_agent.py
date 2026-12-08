"""Writer Agent — compose the final evidence-grounded report text."""
from __future__ import annotations

import importlib.util
import json
import os
from typing import Any

from run_context import get_context


def llm_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY")) and importlib.util.find_spec("anthropic") is not None


def _fmt_pkr_billions(value: float) -> str:
    return f"PKR {value / 1_000_000_000:,.1f} billion"


def _fmt_pct(value: float) -> str:
    return f"{value:.2f}%"


def _fmt_ratio(value: float) -> str:
    return f"{value:.2f}x"


def _eid(row: dict[str, Any] | None) -> str:
    if not row:
        return ""
    return str(row.get("evidence_id") or "")


def compose_structured_report(
    packet: dict[str, Any],
    reasoning: dict[str, Any],
    consistency: dict[str, Any],
    *,
    mode_label: str,
) -> str:
    name = packet.get("name") or "Company"
    entity = packet.get("entity") or "ENTITY"
    currency = packet.get("currency") or "PKR"
    basis = packet.get("basis") or "consolidated"
    keys = reasoning.get("key_figures") or {}
    ctx = get_context()
    cur, prior = ctx.cur, ctx.prev

    rev25 = keys.get("revenue_fy2025") or {}
    rev24 = keys.get("revenue_fy2024") or {}
    ni25 = keys.get("net_income_fy2025") or {}
    ni24 = keys.get("net_income_fy2024") or {}
    growth = keys.get("revenue_growth_fy2025") or {}
    gpm = keys.get("gross_margin_fy2025") or {}
    npm = keys.get("net_margin_fy2025") or {}
    de = keys.get("debt_to_equity_fy2025") or {}
    cr = keys.get("current_ratio_fy2025") or {}

    sections: list[str] = []
    sections.append(
        "FINSIGHT FINANCIAL ANALYSIS REPORT\n"
        f"Generation mode: {mode_label}\n"
        "This report is produced by FinSight's evidence-grounded pipeline. "
        "It is not an official company filing and is not personalized investment advice.\n"
        f"Company: {name} ({entity})\n"
        f"Basis: {basis}\n"
        f"Currency: {currency}\n"
        + (f"Periods covered: {cur} compared with {prior}" if prior
           else f"Period covered: {cur} only (no comparative period available)")
    )

    # 1. Executive Summary
    exec_bits = []
    if rev25.get("value") is not None and growth.get("rounded") is not None:
        exec_bits.append(
            f"In {cur}, {name} reported {basis} revenue of "
            f"{_fmt_pkr_billions(float(rev25['value']))} [{_eid(rev25)}] with revenue growth of "
            f"{_fmt_pct(float(growth['rounded']))} versus {prior} [{_eid(growth)}]."
        )
    elif rev25.get("value") is not None:
        exec_bits.append(
            f"In {cur}, {name} reported {basis} revenue of "
            f"{_fmt_pkr_billions(float(rev25['value']))} [{_eid(rev25)}]. Revenue growth is not "
            "reported because a comparable prior-period revenue figure is unavailable."
        )
    if npm.get("rounded") is not None and cr.get("rounded") is not None:
        exec_bits.append(
            f"Net profit margin was {_fmt_pct(float(npm['rounded']))} [{_eid(npm)}] and the "
            f"current ratio was {_fmt_ratio(float(cr['rounded']))} [{_eid(cr)}]."
        )
    sections.append("1. Executive Summary\n" + " ".join(exec_bits))

    # 2. Company overview
    sections.append(
        "2. Company and Reporting Period Overview\n"
        f"{name} ({entity}) is analysed on a {basis} annual basis in {currency}. "
        "This report uses FinSight cleaned statement facts and Python-computed ratios only. "
        "Quarterly figures are not mixed into the annual comparison."
    )

    # 3–4 Performance / profitability
    perf = []
    if rev25.get("value") is not None and rev24.get("value") is not None:
        perf.append(
            f"Revenue was {_fmt_pkr_billions(float(rev25['value']))} in {cur} [{_eid(rev25)}] "
            f"compared with {_fmt_pkr_billions(float(rev24['value']))} in {prior} [{_eid(rev24)}]."
        )
    if ni25.get("value") is not None and ni24.get("value") is not None:
        perf.append(
            f"Profit for the year was {_fmt_pkr_billions(float(ni25['value']))} in {cur} "
            f"[{_eid(ni25)}] compared with {_fmt_pkr_billions(float(ni24['value']))} in {prior} "
            f"[{_eid(ni24)}]."
        )
    elif ni25.get("value") is not None:
        perf.append(
            f"Profit for the year was {_fmt_pkr_billions(float(ni25['value']))} in {cur} "
            f"[{_eid(ni25)}]."
        )
    if gpm.get("rounded") is not None and npm.get("rounded") is not None:
        perf.append(
            f"Gross profit margin was {_fmt_pct(float(gpm['rounded']))} [{_eid(gpm)}] and "
            f"net profit margin was {_fmt_pct(float(npm['rounded']))} [{_eid(npm)}] in {cur}."
        )
    elif npm.get("rounded") is not None:
        perf.append(
            f"Net profit margin was {_fmt_pct(float(npm['rounded']))} [{_eid(npm)}] in {cur}; "
            "gross profit margin is unavailable for this period."
        )
    sections.append("3. Financial Performance Analysis\n" + " ".join(perf))
    sections.append(
        "4. Revenue and Profitability Analysis\n"
        + " ".join(
            i["text"] + (f" [{' '.join(i['evidence_ids'])}]" if i.get("evidence_ids") else "")
            for i in (reasoning.get("insights") or [])
            if i.get("category") in {"performance", "profitability"}
        )
        or "Insufficient margin evidence for extended profitability narrative."
    )

    # 5–7 Ratios / YoY / liquidity — keep explicit Mid-2 cited comparatives for claim extraction
    computed = { (c.get("period"), c.get("metric")): c for c in packet.get("computed_metrics") or [] }
    gpm24 = computed.get((prior, "GrossProfitMargin")) or {}
    npm24 = computed.get((prior, "NetProfitMargin")) or {}
    de24 = computed.get((prior, "DebtToEquity")) or {}
    cr24 = computed.get((prior, "CurrentRatio")) or {}

    ratio_lines = []
    if de.get("rounded") is not None and de24.get("rounded") is not None:
        ratio_lines.append(
            f"Debt-to-equity (total liabilities / total equity) was "
            f"{_fmt_ratio(float(de['rounded']))} in {cur} [{_eid(de)}], compared with "
            f"{_fmt_ratio(float(de24['rounded']))} in {prior} [{_eid(de24)}]."
        )
    elif de.get("rounded") is not None:
        ratio_lines.append(
            f"Debt-to-equity (total liabilities / total equity) was "
            f"{_fmt_ratio(float(de['rounded']))} in {cur} [{_eid(de)}]."
        )
    if cr.get("rounded") is not None and cr24.get("rounded") is not None:
        ratio_lines.append(
            f"Current ratio was {_fmt_ratio(float(cr['rounded']))} in {cur} [{_eid(cr)}], "
            f"compared with {_fmt_ratio(float(cr24['rounded']))} in {prior} [{_eid(cr24)}]."
        )
    elif cr.get("rounded") is not None:
        ratio_lines.append(
            f"Current ratio was {_fmt_ratio(float(cr['rounded']))} in {cur} [{_eid(cr)}]."
        )
    if not ratio_lines:
        ratio_lines.append(
            "Leverage and liquidity ratios are unavailable for this period because their "
            "statement inputs are missing in the source data (see Limitations)."
        )
    sections.append("5. Financial Ratio Analysis\n" + " ".join(ratio_lines))

    yoy = []
    if gpm.get("rounded") is not None and gpm24.get("rounded") is not None:
        yoy.append(
            f"Gross profit margin was {_fmt_pct(float(gpm['rounded']))} in {cur} [{_eid(gpm)}], "
            f"compared with {_fmt_pct(float(gpm24['rounded']))} in {prior} [{_eid(gpm24)}]."
        )
    if npm.get("rounded") is not None and npm24.get("rounded") is not None:
        yoy.append(
            f"Net profit margin was {_fmt_pct(float(npm['rounded']))} in {cur} [{_eid(npm)}], "
            f"compared with {_fmt_pct(float(npm24['rounded']))} in {prior} [{_eid(npm24)}]."
        )
    yoy.extend(
        i["text"]
        for i in (reasoning.get("insights") or [])
        if i.get("category") in {"performance", "profitability", "solvency", "liquidity"}
    )
    if not prior:
        yoy.append(
            f"No comparative period is available for {cur}, so year-over-year comparisons "
            "and temporal verification are not performed."
        )
    sections.append("6. Year-over-Year Comparisons\n" + " ".join(yoy))
    sections.append(
        "7. Liquidity and Solvency Analysis\n"
        + " ".join(
            i["text"]
            for i in (reasoning.get("insights") or [])
            if i.get("category") in {"liquidity", "solvency"}
        )
        or "Liquidity and solvency insights require current-ratio and leverage evidence."
    )

    # 8 Risk
    risk_text = " ".join(
        f"[{r.get('level')}] {r.get('text')}"
        for r in (reasoning.get("risk_factors") or [])
    )
    sections.append("8. Risk Assessment\n" + risk_text)

    # 9 Market / industry
    news = packet.get("news") or []
    market = packet.get("market") or []
    industry = packet.get("industry") or []
    if news or market or industry:
        bits = []
        for item in news[:3]:
            bits.append(f"Announcement: {item.get('headline') or item}.")
        if market:
            bits.append(
                "Market data registry is present but observations may be empty; "
                "no price-based recommendation is inferred from missing closes."
            )
        if industry:
            bits.append(f"Industry context items available: {len(industry)}.")
        else:
            bits.append("No curated industry peer benchmarks are loaded.")
        sections.append("9. Market and Industry Insights\n" + " ".join(bits))
    else:
        sections.append(
            "9. Market and Industry Insights\n"
            "No supporting news, market, or industry evidence is available in the current packet. "
            "This section is omitted from decision support."
        )

    # 10 Investment outlook
    stance = reasoning.get("investment_stance") or {}
    if stance.get("allowed"):
        sections.append(
            "10. Investment Outlook and Recommendations\n"
            f"Stance: {stance.get('stance')}. {stance.get('rationale')} "
            f"Evidence: {', '.join(stance.get('evidence_ids') or []) or 'n/a'}."
        )
    else:
        sections.append(
            "10. Investment Outlook and Recommendations\n"
            f"No investment recommendation is issued. Reason: {stance.get('rationale')}"
        )

    # 11 Limitations
    lim = [
        "All numerical claims are restricted to FinSight cleaned facts and Python-computed metrics.",
        "LLM components (when enabled) may only narrate provided evidence.",
    ]
    if consistency.get("independence_limited"):
        lim.append(
            f"Independent reference coverage is partial ({cur} still tied to the same annual filing family)."
        )
    derived = packet.get("derived_fields") or []
    if derived:
        lim.append(
            "Derived figures (not printed in the filing, computed from printed lines): "
            + "; ".join(f"{d.get('period')} {d.get('metric')} = TotalAssets - TotalEquity"
                        for d in derived)
            + "."
        )
    gaps = packet.get("data_gaps") or []
    if gaps:
        lim.append(
            "Figures not available from the source data and excluded from analysis "
            "(not treated as zero): "
            + "; ".join(f"{g.get('period')} {g.get('metric')} ({g.get('provenance')})" for g in gaps)
            + "."
        )
    unavailable = packet.get("metrics_unavailable") or []
    if unavailable:
        lim.append(
            "Ratios not computed: "
            + "; ".join(f"{u.get('period')} {u.get('metric')}" for u in unavailable)
            + "."
        )
    for issue in (consistency.get("issues") or [])[:5]:
        lim.append(f"Consistency note: {issue.get('message')}")
    for miss in (consistency.get("unsupported_conclusions") or [])[:5]:
        lim.append(f"Unsupported/missing: {miss.get('message')}")
    sections.append("11. Limitations and Uncertainty\n" + " ".join(lim))

    # 12 References
    evidence_ids = sorted(
        {
            *(f.get("evidence_id") for f in packet.get("facts") or [] if f.get("evidence_id")),
            *(c.get("evidence_id") for c in packet.get("computed_metrics") or [] if c.get("evidence_id")),
        }
    )
    sections.append(
        "12. References and Evidence Citations\n"
        + ", ".join(evidence_ids)
    )

    return "\n\n".join(sections) + "\n"


LLM_WRITER_SYSTEM = """You are the FinSight Writer Agent.
Write a comprehensive financial analysis report using ONLY the JSON packet provided.
Rules:
- Never calculate or invent numbers. Use values and evidence_ids exactly as given.
- After every number, cite [evidence_id].
- Include these numbered sections:
  1. Executive Summary
  2. Company and Reporting Period Overview
  3. Financial Performance Analysis
  4. Revenue and Profitability Analysis
  5. Financial Ratio Analysis
  6. Year-over-Year Comparisons
  7. Liquidity and Solvency Analysis
  8. Risk Assessment
  9. Market and Industry Insights (state if evidence missing)
  10. Investment Outlook and Recommendations (follow investment_stance; if not allowed, refuse recommendation)
  11. Limitations and Uncertainty
  12. References and Evidence Citations
- Distinguish facts, computed metrics, and interpretations.
- Currency is PKR unless stated otherwise.
- Use only the periods present in the packet; if there is no prior period, say so and do not
  write year-over-year comparisons.
- State every item in data_gaps and metrics_unavailable as unavailable; never treat it as zero.
- Label every item in derived_fields as derived.
- Begin with a one-line label that this is a FinSight generated analysis report.
"""


def compose_llm_report(
    packet: dict[str, Any],
    reasoning: dict[str, Any],
    consistency: dict[str, Any],
) -> str:
    import anthropic

    payload = {
        "retriever_packet": {
            "entity": packet.get("entity"),
            "name": packet.get("name"),
            "currency": packet.get("currency"),
            "basis": packet.get("basis"),
            "facts": packet.get("facts"),
            "computed_metrics": packet.get("computed_metrics"),
            "headline_fy2025": packet.get("headline_fy2025"),
            "current_period": get_context().cur,
            "prior_period": get_context().prev,
            "data_gaps": packet.get("data_gaps"),
            "derived_fields": packet.get("derived_fields"),
            "metrics_unavailable": packet.get("metrics_unavailable"),
            "news": packet.get("news"),
            "market": packet.get("market"),
            "industry": packet.get("industry"),
        },
        "reasoning": reasoning,
        "consistency": consistency,
    }
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=os.getenv("FINSIGHT_MODEL", "claude-sonnet-4-5"),
        max_tokens=3500,
        system=LLM_WRITER_SYSTEM,
        messages=[{"role": "user", "content": json.dumps(payload)}],
    )
    return "".join(block.text for block in msg.content if block.type == "text").strip() + "\n"


def write_report(
    packet: dict[str, Any],
    reasoning: dict[str, Any],
    consistency: dict[str, Any],
    *,
    use_llm: bool = True,
) -> dict[str, Any]:
    if use_llm and llm_available():
        text = compose_llm_report(packet, reasoning, consistency)
        mode = "multi_agent_llm"
        mode_note = "Writer Agent used Anthropic LLM over Retriever/Reasoning/Consistency packets."
    else:
        text = compose_structured_report(
            packet, reasoning, consistency, mode_label="multi_agent_deterministic"
        )
        mode = "multi_agent_deterministic"
        mode_note = (
            "Fallback deterministic Writer Agent used (no ANTHROPIC_API_KEY / anthropic package). "
            "This is NOT an LLM-generated report."
        )
    return {
        "agent": "writer",
        "generation_mode": mode,
        "mode_note": mode_note,
        "report_text": text,
    }
