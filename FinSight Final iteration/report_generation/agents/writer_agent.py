"""Writer Agent — compose concise, analyst-friendly evidence-grounded reports.

Deterministic and LLM modes share the same section structure. Numbers stay
evidence-grounded; evidence IDs remain machine-citable as [ID] for claim
extraction, while HTML rendering turns them into expandable chips.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from run_context import get_context

from llm_client import complete as groq_complete
from llm_client import llm_available
from llm_client import model_name as groq_model_name

logger = logging.getLogger(__name__)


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


def _cite(row: dict[str, Any] | None) -> str:
    eid = _eid(row)
    return f" [{eid}]" if eid else ""


def _bold(row: dict[str, Any] | None, kind: str) -> str | None:
    """Bold a figure with its evidence ID inside the markers so claim extraction still matches."""
    text = _fmt(row, kind)
    if text is None:
        return None
    # CLAIM_RE requires number then optional period phrase then [ID] with only whitespace between.
    # Keep the ID inside **…** so markdown close markers do not break extraction.
    return f"**{text}{_cite(row)}**"


def _bold_text(text: str, row: dict[str, Any] | None = None) -> str:
    cite = _cite(row) if row is not None else ""
    return f"**{text}{cite}**"


def _val(row: dict[str, Any] | None, kind: str) -> float | None:
    if not row:
        return None
    if kind == "money":
        raw = row.get("value")
    else:
        raw = row.get("rounded")
        if raw is None:
            raw = row.get("value")
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _fmt(row: dict[str, Any] | None, kind: str) -> str | None:
    value = _val(row, kind)
    if value is None:
        return None
    if kind == "money":
        return _fmt_pkr_billions(value)
    if kind == "pct":
        return _fmt_pct(value)
    return _fmt_ratio(value)


def _delta_money(cur_row: dict[str, Any] | None, prior_row: dict[str, Any] | None) -> str | None:
    a, b = _val(prior_row, "money"), _val(cur_row, "money")
    if a is None or b is None or a == 0:
        return None
    pct = (b - a) / abs(a) * 100
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.2f}%"


def _delta_pp(cur_row: dict[str, Any] | None, prior_row: dict[str, Any] | None) -> str | None:
    a, b = _val(prior_row, "pct"), _val(cur_row, "pct")
    if a is None or b is None:
        return None
    d = b - a
    return f"{d:+.2f} pp"


def _delta_ratio(cur_row: dict[str, Any] | None, prior_row: dict[str, Any] | None) -> str | None:
    a, b = _val(prior_row, "ratio"), _val(cur_row, "ratio")
    if a is None or b is None:
        return None
    d = b - a
    return f"{d:+.2f}x"


def _lookup_key_figures(keys: dict[str, Any], cur: str, prior: str | None) -> dict[str, Any]:
    """Resolve key figures for any company/period (not SYS-hardcoded)."""
    # Prefer period-agnostic aliases if present; fall back to legacy SYS-era keys.
    def pick(*names: str) -> dict[str, Any]:
        for name in names:
            row = keys.get(name)
            if row:
                return row
        return {}

    cur_l = (cur or "").lower()
    prior_l = (prior or "").lower() if prior else ""
    return {
        "revenue_cur": pick(f"revenue_{cur_l}", "revenue_current", "revenue_fy2025"),
        "revenue_prior": pick(f"revenue_{prior_l}", "revenue_prior", "revenue_fy2024"),
        "ni_cur": pick(f"net_income_{cur_l}", "net_income_current", "net_income_fy2025"),
        "ni_prior": pick(f"net_income_{prior_l}", "net_income_prior", "net_income_fy2024"),
        "growth": pick(f"revenue_growth_{cur_l}", "revenue_growth_current", "revenue_growth_fy2025"),
        "gpm_cur": pick(f"gross_margin_{cur_l}", "gross_margin_current", "gross_margin_fy2025"),
        "npm_cur": pick(f"net_margin_{cur_l}", "net_margin_current", "net_margin_fy2025"),
        "de_cur": pick(f"debt_to_equity_{cur_l}", "debt_to_equity_current", "debt_to_equity_fy2025"),
        "cr_cur": pick(f"current_ratio_{cur_l}", "current_ratio_current", "current_ratio_fy2025"),
    }


def _find_metric(computed: list[dict[str, Any]], period: str | None, name: str) -> dict[str, Any]:
    if not period:
        return {}
    for row in computed:
        if row.get("period") == period and row.get("metric") == name:
            return row
    return {}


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
    computed = packet.get("computed_metrics") or []
    ctx = get_context()
    cur, prior = ctx.cur, ctx.prev
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    fig = _lookup_key_figures(keys, cur, prior)
    rev_c, rev_p = fig["revenue_cur"], fig["revenue_prior"]
    ni_c, ni_p = fig["ni_cur"], fig["ni_prior"]
    growth, gpm_c, npm_c = fig["growth"], fig["gpm_cur"], fig["npm_cur"]
    de_c, cr_c = fig["de_cur"], fig["cr_cur"]
    gpm_p = _find_metric(computed, prior, "GrossProfitMargin")
    npm_p = _find_metric(computed, prior, "NetProfitMargin")
    de_p = _find_metric(computed, prior, "DebtToEquity")
    cr_p = _find_metric(computed, prior, "CurrentRatio")

    # Track which topics already narrated to prevent repetition.
    used: set[str] = set()

    sections: list[str] = []

    # A. Header
    period_line = (
        f"Periods: {cur} vs {prior}" if prior else f"Period: {cur} (no comparative period)"
    )
    sections.append(
        "FINSIGHT FINANCIAL INTELLIGENCE REPORT\n"
        f"Company: {name} ({entity})\n"
        f"{period_line}\n"
        f"Reporting basis: {basis}\n"
        f"Currency: {currency}\n"
        f"Generated: {generated}\n"
        f"Generation mode: {mode_label}\n"
        "Not an official company filing. Not investment advice."
    )

    # B. Executive Summary (3–5 sentences, highlight only top findings)
    exec_bits: list[str] = []
    growth_v = _val(growth, "pct")
    rev_c_fmt = _fmt(rev_c, "money")
    if rev_c_fmt and growth_v is not None:
        direction = "grew" if growth_v >= 0 else "declined"
        exec_bits.append(
            f"{name} {direction} revenue by {_bold_text(_fmt_pct(abs(growth_v)), growth)} to "
            f"{_bold(rev_c, 'money')} in {cur}."
        )
        used.add("revenue")
        used.add("growth")
    elif rev_c_fmt:
        exec_bits.append(
            f"{name} reported revenue of {_bold(rev_c, 'money')} in {cur}."
        )
        used.add("revenue")

    ni_c_fmt = _fmt(ni_c, "money")
    if ni_c_fmt:
        ni_v = _val(ni_c, "money") or 0
        label = "net income" if ni_v >= 0 else "net loss"
        exec_bits.append(f"{label.capitalize()} was {_bold(ni_c, 'money')}.")
        used.add("net_income")

    npm_fmt = _fmt(npm_c, "pct")
    cr_fmt = _fmt(cr_c, "ratio")
    if npm_fmt and cr_fmt:
        exec_bits.append(
            f"Net profit margin stood at {_bold(npm_c, 'pct')} with a current ratio of "
            f"{_bold(cr_c, 'ratio')}."
        )
        used.add("npm")
        used.add("cr")
    elif npm_fmt:
        exec_bits.append(f"Net profit margin was {_bold(npm_c, 'pct')}.")
        used.add("npm")

    issues = consistency.get("issues") or []
    if issues:
        exec_bits.append(
            f"{len(issues)} cross-source restatement difference(s) require analyst attention "
            "(see Verification)."
        )
        used.add("restatement_flag")

    if not exec_bits:
        exec_bits.append(
            f"Insufficient headline figures are available for {name} in {cur}."
        )
    sections.append("## Executive Summary\n" + " ".join(exec_bits[:5]))

    # C. Key Financial Indicators (table — primary home for numbers)
    # Inline [evidence_id] beside each figure so claim extraction still works.
    def cell(row: dict[str, Any] | None, kind: str) -> str:
        return _bold(row, kind) or "—"

    kpi_rows = [
        ("Revenue", rev_c, rev_p, "money", _delta_money(rev_c, rev_p)),
        ("Net Income", ni_c, ni_p, "money", _delta_money(ni_c, ni_p)),
        ("Gross Profit Margin", gpm_c, gpm_p, "pct", _delta_pp(gpm_c, gpm_p)),
        ("Net Profit Margin", npm_c, npm_p, "pct", _delta_pp(npm_c, npm_p)),
        ("Current Ratio", cr_c, cr_p, "ratio", _delta_ratio(cr_c, cr_p)),
        ("Debt-to-Equity", de_c, de_p, "ratio", _delta_ratio(de_c, de_p)),
    ]

    prior_label = prior or "Prior"
    table_lines = [
        f"Metric | {cur} | {prior_label} | Change",
        "---|---|---|---",
    ]
    for label, cur_row, prior_row, kind, delta in kpi_rows:
        if _fmt(cur_row, kind) is None and _fmt(prior_row, kind) is None:
            continue
        # Change is display-only (pp / signed %). Citations live on the value cells.
        change_cell = f"**{delta}**" if delta else "—"
        table_lines.append(
            f"{label} | {cell(cur_row, kind)} | {cell(prior_row, kind)} | {change_cell}"
        )
    if growth_v is not None:
        table_lines.append(
            f"Revenue Growth | {_bold_text(_fmt_pct(growth_v), growth)} | — | "
            f"**{_fmt_pct(growth_v)} YoY**"
        )
    sections.append("## Key Financial Indicators\n" + "\n".join(table_lines))
    used.update({"revenue", "growth", "net_income", "gpm", "npm", "cr", "de"})

    # D. Financial Performance — concise; each figure carries its own [evidence_id]
    perf_parts: list[str] = []
    if rev_c_fmt and prior and _fmt(rev_p, "money") and growth_v is not None:
        verb = "Increased" if growth_v >= 0 else "Decreased"
        perf_parts.append(
            f"**Revenue.** {verb} by {_bold_text(_fmt_pct(abs(growth_v)), growth)}, from "
            f"{_bold(rev_p, 'money')} to {_bold(rev_c, 'money')}."
        )
    elif rev_c_fmt:
        perf_parts.append(
            f"**Revenue.** {_bold(rev_c, 'money')} in {cur}; no usable prior-period comparison."
        )

    if _fmt(gpm_c, "pct") and _fmt(gpm_p, "pct"):
        d = _delta_pp(gpm_c, gpm_p) or "0.00 pp"
        if d.startswith("+"):
            gpm_line = (
                f"**Profitability.** Gross profit margin improved by **{d[1:]}**, "
                f"from {_bold(gpm_p, 'pct')} to {_bold(gpm_c, 'pct')}."
            )
        else:
            gpm_line = (
                f"**Profitability.** Gross profit margin changed by **{d}**, "
                f"from {_bold(gpm_p, 'pct')} to {_bold(gpm_c, 'pct')}."
            )
        if _fmt(npm_c, "pct") and _fmt(npm_p, "pct"):
            dn = _delta_pp(npm_c, npm_p) or "0.00 pp"
            gpm_line += (
                f" Net profit margin moved **{dn}**, from {_bold(npm_p, 'pct')} to "
                f"{_bold(npm_c, 'pct')}."
            )
        perf_parts.append(gpm_line)
    elif _fmt(npm_c, "pct"):
        perf_parts.append(
            f"**Profitability.** Net profit margin was {_bold(npm_c, 'pct')} in {cur}."
        )

    if _fmt(cr_c, "ratio"):
        cr_v = _val(cr_c, "ratio") or 0
        tone = "comfortable" if cr_v >= 1.5 else ("adequate" if cr_v >= 1.0 else "tight")
        line = f"**Liquidity.** Current ratio of {_bold(cr_c, 'ratio')} is {tone}"
        if _fmt(cr_p, "ratio"):
            line += f" (prior {_bold(cr_p, 'ratio')})"
        line += "."
        perf_parts.append(line)

    if _fmt(de_c, "ratio"):
        de_v = _val(de_c, "ratio") or 0
        lev = "low" if de_v < 1 else ("moderate" if de_v < 2 else "elevated")
        line = (
            f"**Solvency.** Debt-to-equity of {_bold(de_c, 'ratio')} indicates {lev} leverage"
        )
        if _fmt(de_p, "ratio"):
            line += f" (prior {_bold(de_p, 'ratio')})"
        line += "."
        perf_parts.append(line)

    if not perf_parts:
        perf_parts.append("Insufficient comparative evidence for a performance narrative.")
    sections.append("## Financial Performance\n" + "\n\n".join(perf_parts))

    # E. Important Findings (distinct cards; insights not already covered)
    findings: list[str] = []
    for insight in reasoning.get("insights") or []:
        cat = insight.get("category") or ""
        # Skip categories already covered in performance subsections.
        if cat in {"performance", "profitability", "liquidity", "solvency"}:
            continue
        text = insight.get("text") or ""
        eids = [e for e in (insight.get("evidence_ids") or []) if e]
        findings.append(
            f"### Finding — {cat.replace('_', ' ').title()}\n"
            f"{text}\n"
            f"Evidence: " + " ".join(f"[{e}]" for e in eids)
        )

    for anomaly in reasoning.get("anomalies") or []:
        eids = [e for e in (anomaly.get("evidence_ids") or []) if e]
        findings.append(
            f"### Finding — {anomaly.get('code', 'anomaly').replace('_', ' ').title()}\n"
            f"**What changed:** {anomaly.get('message')}\n"
            f"**Why it matters:** Formula-level or ratio threshold signal requiring review "
            f"(not proof of misconduct).\n"
            f"Evidence: " + " ".join(f"[{e}]" for e in eids)
        )

    # Restatement / verification findings once
    for issue in (consistency.get("issues") or [])[:6]:
        msg = issue.get("message") or str(issue)
        findings.append(
            f"### Finding — Cross-Source Difference\n"
            f"**What changed:** {msg}\n"
            f"**Why it matters:** Generation and independent reference figures disagree; "
            f"may reflect restatement. Does not by itself prove error or fraud."
        )

    if not findings:
        findings.append(
            "### Finding — No Elevated Signals\n"
            "No formula-level anomalies or unused insight categories beyond the KPI and "
            "performance sections. Operational and market risks outside this evidence store "
            "are not assessed here."
        )
    sections.append("## Important Findings\n" + "\n\n".join(findings))

    # F. Verification and Trust
    ver_lines = [
        "Statuses below are from prior verification feedback and consistency checks "
        "bundled into this generation packet."
    ]
    feedback = packet.get("verification_feedback") or []
    # Also surface from reasoning risk factors that are verification_feedback tagged
    for rf in reasoning.get("risk_factors") or []:
        text = rf.get("text") or ""
        if "verification_feedback" in (rf.get("level") or "") or text.startswith(
            "Prior verification"
        ):
            ver_lines.append(f"- {text}")
    for issue in (consistency.get("issues") or [])[:8]:
        ver_lines.append(f"- Restatement / consistency: {issue.get('message')}")
    for miss in (consistency.get("unsupported_conclusions") or [])[:5]:
        ver_lines.append(f"- Unsupported / missing: {miss.get('message')}")
    if len(ver_lines) == 1:
        ver_lines.append("- No verification discrepancies were packaged with this run.")
    sections.append("## Verification and Trust Assessment\n" + "\n".join(ver_lines))

    # G. Temporal Anomalies and Causes — only if artefacts exist in packet
    causes_bits = packet.get("causes_findings") or reasoning.get("causes_findings") or []
    temporal_bits = packet.get("temporal_anomalies") or []
    if causes_bits or temporal_bits:
        blocks = []
        for t in temporal_bits:
            blocks.append(
                f"### Detected anomaly\n{t.get('title') or t.get('message')}\n"
                f"Evidence: " + " ".join(f"[{e}]" for e in (t.get('evidence_ids') or []) if e)
            )
        for c in causes_bits:
            blocks.append(
                f"### Possible explanation\n{c.get('text') or c.get('message')}\n"
                f"Confidence: {c.get('confidence') or 'as packaged'}\n"
                f"Evidence: " + " ".join(f"[{e}]" for e in (c.get('evidence_ids') or []) if e)
            )
        sections.append("## Temporal Anomalies and Causes\n" + "\n\n".join(blocks))
    else:
        sections.append(
            "## Temporal Anomalies and Causes\n"
            "Not integrated for this report packet. Absence of this section is a coverage "
            "gap, not evidence of zero anomalies or verified financial health."
        )

    # H. Limitations (concise) + expandable methodology
    lim = [
        "Figures are restricted to FinSight cleaned facts and Python-computed metrics.",
        "LLM components (when enabled) may only narrate provided evidence.",
        "No buy/sell recommendation is issued from this packet alone.",
    ]
    if consistency.get("independence_limited"):
        lim.append(
            f"Independent reference coverage is partial ({cur} may share the same filing family)."
        )
    gaps = packet.get("data_gaps") or []
    if gaps:
        lim.append(
            "Unavailable inputs (not treated as zero): "
            + "; ".join(f"{g.get('period')} {g.get('metric')}" for g in gaps[:8])
            + ("…" if len(gaps) > 8 else "")
            + "."
        )
    unavailable = packet.get("metrics_unavailable") or []
    if unavailable:
        lim.append(
            "Ratios not computed: "
            + "; ".join(f"{u.get('period')} {u.get('metric')}" for u in unavailable[:8])
            + "."
        )
    sections.append(
        "## Limitations and Methodology\n"
        + "\n".join(f"- {x}" for x in lim)
        + "\n\n"
        + "<details><summary>Technical methodology</summary>\n"
        + "Pipeline: cleaned statement facts → Python metrics → Retriever/Reasoning/"
        "Consistency packets → Writer. Evidence IDs preserve claim-to-source traceability "
        "for verification. Cross-source differences are disclosed, not silently reconciled.\n"
        + "</details>"
    )

    # I. Evidence and References
    evidence_ids = sorted(
        {
            *(f.get("evidence_id") for f in packet.get("facts") or [] if f.get("evidence_id")),
            *(
                c.get("evidence_id")
                for c in packet.get("computed_metrics") or []
                if c.get("evidence_id")
            ),
        }
    )
    sections.append(
        "## Evidence and References\n"
        "<details><summary>Expand evidence ID catalogue "
        f"({len(evidence_ids)} ids)</summary>\n"
        + ", ".join(evidence_ids)
        + "\n</details>"
    )

    # Optional outlook — keep short, once
    stance = reasoning.get("investment_stance") or {}
    if stance.get("allowed"):
        sections.append(
            "## Outlook (Historicals Only)\n"
            f"{stance.get('rationale')} "
            f"Evidence: {', '.join(f'[{e}]' for e in (stance.get('evidence_ids') or []) if e)}."
        )
    else:
        sections.append(
            "## Outlook (Historicals Only)\n"
            f"No investment recommendation. {stance.get('rationale') or 'Insufficient forward-looking evidence.'}"
        )

    return "\n\n".join(sections) + "\n"


LLM_WRITER_SYSTEM = """You are the FinSight Writer Agent (Groq).
Write a professional, analyst-style financial intelligence report using ONLY the JSON packet.
Rules:
- Never calculate, recompute, invent, or modify financial figures. Use values and evidence_ids exactly as given.
- Never invent evidence IDs or citations. Cite only IDs present in the packet.
- After every numeric claim that should be verifiable, cite [evidence_id] immediately after the number (same bold span): e.g. **PKR 80.4 billion [SYS-FY2025-Revenue]** or **19.15% [SYS-FY2025-RevenueGrowth]**.
- Bold important monetary values and percentages using **double asterisks**, keeping the [evidence_id] inside the bold markers.
- Do NOT repeat the same metric narrative in multiple sections.
- Do NOT invent Causes / temporal anomaly / peer explanations. If none are in the packet, say they are not available for this company-period.
- Clearly distinguish:
  1) Verified observations (supported by evidence IDs),
  2) Evidence-supported explanations,
  3) Possible causes that require further investigation (never present these as confirmed facts).
- If evidence is insufficient to confirm a cause, state explicitly that the cause cannot be confirmed.
- Risk comments must be interpretations of supplied signals only, not proof of fraud or misconduct.
- Avoid generic filler and repetitive sentences. Be specific to the company and reporting period in the packet.
- Use this exact structure and headings:

FINSIGHT FINANCIAL INTELLIGENCE REPORT
(header lines: Company, Periods, Reporting basis, Currency, Generated, Generation mode: AI Writer (Groq))

## Executive Summary
(3-5 sentences; highlight only the most important findings)

## Key Financial Indicators
(Markdown table: Metric | current FY | prior FY | Change; then one Evidence: [id] ... line)

## Financial Performance
(Subsections **Revenue.** **Profitability.** **Liquidity.** **Solvency.** concise ratio analysis)

## Important Findings
(Visually distinct ### Finding cards; what changed / why it matters / Evidence)

## Verification and Trust Assessment
(Verified / contradicted / unverifiable / restatement warnings; bullet list)

## Temporal Anomalies and Causes
(Only if packet contains artefacts; label possible causes as requiring further investigation; otherwise state not available)

## Cross-Company and Peer Context
(Only if peer/cross-company artefacts exist in the packet; otherwise state not available)

## Risk Interpretation
(Interpretation of supplied risk or anomaly signals only; not a fraud conclusion)

## Limitations and Methodology
(Short bullets + optional <details> methodology)

## Evidence and References
(<details> catalogue of evidence IDs from the packet only)

## Outlook and Further Investigation
(Follow investment_stance; refuse buy/sell recommendations when not allowed; recommend further investigation where evidence is incomplete)

- Distinguish facts, computed metrics, and interpretations.
- Currency is PKR unless stated otherwise.
- If there is no prior period, say so and skip YoY invented comparisons.
- State data_gaps and metrics_unavailable as unavailable; never treat as zero.
"""


def compose_llm_report(
    packet: dict[str, Any],
    reasoning: dict[str, Any],
    consistency: dict[str, Any],
) -> str:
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
            "causes_findings": packet.get("causes_findings"),
            "temporal_anomalies": packet.get("temporal_anomalies"),
            "verification_feedback": packet.get("verification_feedback"),
        },
        "reasoning": reasoning,
        "consistency": consistency,
    }
    text = groq_complete(LLM_WRITER_SYSTEM, json.dumps(payload))
    return text.rstrip() + "\n"


def write_report(
    packet: dict[str, Any],
    reasoning: dict[str, Any],
    consistency: dict[str, Any],
    *,
    use_llm: bool = True,
) -> dict[str, Any]:
    if use_llm and llm_available():
        try:
            text = compose_llm_report(packet, reasoning, consistency)
            mode = "multi_agent_llm_groq"
            mode_note = (
                f"Writer Agent used Groq model {groq_model_name()} over "
                "Retriever/Reasoning/Consistency packets."
            )
            logger.info("Mid-2 report writer: groq (%s)", groq_model_name())
            return {
                "agent": "writer",
                "generation_mode": mode,
                "mode_note": mode_note,
                "report_text": text,
            }
        except Exception as error:  # noqa: BLE001 - any LLM failure must fall back
            logger.warning(
                "Groq writer failed (%s); falling back to deterministic template writer",
                type(error).__name__,
            )

    text = compose_structured_report(
        packet, reasoning, consistency, mode_label="multi_agent_deterministic"
    )
    mode = "multi_agent_deterministic"
    if use_llm and not llm_available():
        mode_note = (
            "Deterministic template writer used (GROQ_API_KEY missing or groq package "
            "unavailable). Same section structure as AI Writer mode."
        )
        logger.info("Mid-2 report writer: template (groq unavailable)")
    elif use_llm:
        mode_note = (
            "Deterministic template writer used after Groq API failure. "
            "Same section structure as AI Writer mode."
        )
        logger.info("Mid-2 report writer: template (groq fallback)")
    else:
        mode_note = "Deterministic template writer selected (AI Writer disabled for this run)."
        logger.info("Mid-2 report writer: template (selected)")
    return {
        "agent": "writer",
        "generation_mode": mode,
        "mode_note": mode_note,
        "report_text": text,
    }
