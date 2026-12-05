"""Writer agent: the LLM only EXPLAINS numbers the engine computed. Falls back to a template
(offline mode) so tests and demos work without an API key."""
from __future__ import annotations
import json
from . import llm
from .store import EvidenceStore
from .schema import prior_period

SYSTEM = """You are a financial analyst writing a short, factual company report.
Rules:
- Use ONLY the facts and metrics in the JSON. Never calculate, estimate or invent numbers.
- Write 3-4 short paragraphs (performance, profitability, balance sheet).
- After EVERY number, cite its evidence ID in square brackets, e.g. [AAPL-FY2024-Revenue].
- Name the reporting period (e.g. FY2024) in every sentence that contains a number.
- Write negative growth with a minus sign (e.g. -3.0%).
- Formats: dollar amounts in billions with one decimal ($391.0 billion); percentages with one
  decimal (46.2%); ratios with two decimals and an x (5.41x); EPS as $6.11 per share."""


def fmt_usd(m: float) -> str:
    return f"${m / 1000:,.1f} billion"


def _payload(store: EvidenceStore, entity: str, period: str) -> list[dict]:
    keep = {period, prior_period(period)}
    return [{"id": f.id, "metric": f.metric, "period": f.period, "value": round(f.value, 4), "unit": f.unit}
            for f in store.all() if f.entity == entity and f.period in keep]


def template_report(store: EvidenceStore, entity: str, period: str) -> str:
    g = lambda m: store.get(entity, m, period)
    parts = []
    rev, gr, eps = g("Revenue"), g("RevenueGrowth"), g("EPS")
    if rev:
        s = f"In {period}, {entity} reported revenue of {fmt_usd(rev.value)} [{rev.id}]"
        if gr:
            s += f", with revenue growth of {gr.value:.1f}% versus the prior year [{gr.id}]"
        s += "."
        if eps:
            s += f" Basic earnings per share were ${eps.value:.2f} per share in {period} [{eps.id}]."
        parts.append(s)
    gm, nm = g("GrossMargin"), g("NetMargin")
    if gm and nm:
        parts.append(f"Profitability in {period} was solid: the gross margin was {gm.value:.1f}% [{gm.id}] "
                     f"and the net margin was {nm.value:.1f}% [{nm.id}].")
    elif gm:
        parts.append(f"Profitability in {period}: the gross margin was {gm.value:.1f}% [{gm.id}].")
    elif nm:
        parts.append(f"Profitability in {period}: the net margin was {nm.value:.1f}% [{nm.id}].")
    de, cr = g("DebtToEquity"), g("CurrentRatio")
    if de and cr:
        parts.append(f"On the balance sheet in {period}, the debt-to-equity ratio was {de.value:.2f}x [{de.id}] "
                     f"and the current ratio was {cr.value:.2f}x [{cr.id}].")
    elif de:
        parts.append(f"On the balance sheet in {period}, the debt-to-equity ratio was {de.value:.2f}x [{de.id}].")
    elif cr:
        parts.append(f"On the balance sheet in {period}, the current ratio was {cr.value:.2f}x [{cr.id}].")
    return "\n\n".join(parts)


def generate_report(store: EvidenceStore, entity: str, period: str, use_llm: bool = True) -> tuple[str, str]:
    """Returns (report_text, mode) where mode is 'llm' or 'template'."""
    if use_llm and llm.available():
        text = llm.complete(SYSTEM, json.dumps({"entity": entity, "period": period,
                                                "evidence": _payload(store, entity, period)}))
        return text.strip(), "llm"
    return template_report(store, entity, period), "template"
