"""Reasoning Agent — interpret verified figures; never invent calculations."""
from __future__ import annotations

from typing import Any

from run_context import get_context


def _find_metric(computed: list[dict[str, Any]], period: str, name: str) -> dict[str, Any] | None:
    for row in computed:
        if row.get("period") == period and row.get("metric") == name:
            return row
    return None


def _find_fact(facts: list[dict[str, Any]], period: str, name: str) -> dict[str, Any] | None:
    for row in facts:
        if row.get("period") == period and row.get("metric") == name:
            return row
    return None


def reason_over_evidence(packet: dict[str, Any]) -> dict[str, Any]:
    facts = packet.get("facts") or []
    computed = packet.get("computed_metrics") or []
    insights: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []

    # Variable names keep the SYS-era suffixes: *25 = current period, *24 = prior period.
    ctx = get_context()
    cur, prior = ctx.cur, ctx.prev
    growth = _find_metric(computed, cur, "RevenueGrowth")
    gpm25 = _find_metric(computed, cur, "GrossProfitMargin")
    gpm24 = _find_metric(computed, prior, "GrossProfitMargin")
    npm25 = _find_metric(computed, cur, "NetProfitMargin")
    npm24 = _find_metric(computed, prior, "NetProfitMargin")
    de25 = _find_metric(computed, cur, "DebtToEquity")
    de24 = _find_metric(computed, prior, "DebtToEquity")
    cr25 = _find_metric(computed, cur, "CurrentRatio")
    cr24 = _find_metric(computed, prior, "CurrentRatio")
    rev25 = _find_fact(facts, cur, "Revenue")
    rev24 = _find_fact(facts, prior, "Revenue")
    ni25 = _find_fact(facts, cur, "NetIncome")
    ni24 = _find_fact(facts, prior, "NetIncome")

    def add_insight(category: str, text: str, evidence_ids: list[str], claim_type: str = "interpretation"):
        insights.append(
            {
                "category": category,
                "text": text,
                "evidence_ids": [e for e in evidence_ids if e],
                "claim_type": claim_type,
            }
        )

    if growth and growth.get("rounded") is not None:
        direction = "increased" if float(growth["rounded"]) >= 0 else "decreased"
        add_insight(
            "performance",
            f"Revenue {direction} by {abs(float(growth['rounded'])):g}% in {cur} versus {prior} "
            f"(Python-computed growth; formula={growth.get('formula')}).",
            [growth.get("evidence_id"), *(growth.get("inputs") or [])],
        )

    if gpm25 and gpm24 and gpm25.get("rounded") is not None and gpm24.get("rounded") is not None:
        delta = float(gpm25["rounded"]) - float(gpm24["rounded"])
        add_insight(
            "profitability",
            f"Gross profit margin moved from {gpm24['rounded']}% in {prior} to "
            f"{gpm25['rounded']}% in {cur} (change {delta:+.2f} percentage points).",
            [gpm25.get("evidence_id"), gpm24.get("evidence_id")],
        )

    if npm25 and npm24 and npm25.get("rounded") is not None and npm24.get("rounded") is not None:
        delta = float(npm25["rounded"]) - float(npm24["rounded"])
        add_insight(
            "profitability",
            f"Net profit margin moved from {npm24['rounded']}% in {prior} to "
            f"{npm25['rounded']}% in {cur} (change {delta:+.2f} percentage points).",
            [npm25.get("evidence_id"), npm24.get("evidence_id")],
        )

    if de25 and de24 and de25.get("rounded") is not None and de24.get("rounded") is not None:
        add_insight(
            "solvency",
            f"Debt-to-equity (total liabilities/equity) was {de25['rounded']}x in {cur} "
            f"versus {de24['rounded']}x in {prior}.",
            [de25.get("evidence_id"), de24.get("evidence_id")],
        )
    if de25 and de25.get("rounded") is not None:
        if float(de25["rounded"]) > 2.0:
            anomalies.append(
                {
                    "code": "high_leverage",
                    "message": "Debt-to-equity above 2.0x may indicate elevated leverage risk.",
                    "evidence_ids": [de25.get("evidence_id")],
                }
            )

    if cr25 and cr24 and cr25.get("rounded") is not None and cr24.get("rounded") is not None:
        add_insight(
            "liquidity",
            f"Current ratio was {cr25['rounded']}x in {cur} versus {cr24['rounded']}x in {prior}.",
            [cr25.get("evidence_id"), cr24.get("evidence_id")],
        )
    if cr25 and cr25.get("rounded") is not None:
        if float(cr25["rounded"]) < 1.0:
            anomalies.append(
                {
                    "code": "weak_liquidity",
                    "message": "Current ratio below 1.0x indicates current liabilities exceed current assets.",
                    "evidence_ids": [cr25.get("evidence_id")],
                }
            )

    # Identity sanity: gross profit vs revenue - cogs if all present
    for period in tuple(reversed(ctx.periods)):
        rev = _find_fact(facts, period, "Revenue")
        cogs = _find_fact(facts, period, "CostOfRevenue")
        gp = _find_fact(facts, period, "GrossProfit")
        if rev and cogs and gp and None not in (rev.get("value"), cogs.get("value"), gp.get("value")):
            expected = float(rev["value"]) - float(cogs["value"])
            delta = abs(expected - float(gp["value"]))
            # 1 PKR, or one unit of the printed scale (figures reported in thousands).
            tolerance = max(1.0, *(float(f.get("unit_scale_factor") or 1) for f in (rev, cogs, gp)))
            if delta > tolerance:
                anomalies.append(
                    {
                        "code": "gross_profit_identity",
                        "message": f"{period}: GrossProfit does not equal Revenue - CostOfRevenue (delta={delta}).",
                        "evidence_ids": [
                            rev.get("evidence_id"),
                            cogs.get("evidence_id"),
                            gp.get("evidence_id"),
                        ],
                    }
                )

    risk_factors: list[dict[str, Any]] = []
    if anomalies:
        for a in anomalies:
            risk_factors.append(
                {
                    "level": "elevated",
                    "text": a["message"],
                    "evidence_ids": a.get("evidence_ids") or [],
                }
            )
    else:
        risk_factors.append(
            {
                "level": "moderate_disclosure",
                "text": (
                    "No formula-level anomalies detected in the available annual evidence. "
                    "This does not eliminate operational, currency, concentration, or market risks "
                    "that are outside the current evidence store."
                ),
                "evidence_ids": [],
            }
        )

    investment_stance = {
        "allowed": False,
        "stance": "no_recommendation",
        "rationale": (
            "Investment recommendations are withheld unless broader market, peer, and forward-looking "
            "evidence packs are available. Current packet is limited to historical annual statements "
            "and computed ratios."
        ),
        "evidence_ids": [],
    }
    # Only allow a cautious outlook label when we have growth + liquidity evidence
    growth_positive = bool(growth and growth.get("rounded") is not None
                           and float(growth["rounded"]) > 0)
    liquidity_ok = bool(cr25 and cr25.get("rounded") is not None and float(cr25["rounded"]) >= 1.0)
    if growth and cr25 and not anomalies and growth_positive and liquidity_ok:
        investment_stance = {
            "allowed": True,
            "stance": "neutral_to_constructive_on_historicals_only",
            "rationale": (
                "Historical annuals show positive revenue growth and current ratio above 1.0x, "
                "but this is not a buy/sell recommendation. Outlook is descriptive of verified "
                "historicals only."
            ),
            "evidence_ids": [growth.get("evidence_id"), cr25.get("evidence_id")],
        }

    return {
        "agent": "reasoning",
        "insights": insights,
        "anomalies": anomalies,
        "risk_factors": risk_factors,
        "investment_stance": investment_stance,
        "key_figures": {
            # Legacy SYS-era aliases (kept for older consumers / tests).
            "revenue_fy2025": rev25,
            "revenue_fy2024": rev24,
            "net_income_fy2025": ni25,
            "net_income_fy2024": ni24,
            "revenue_growth_fy2025": growth,
            "gross_margin_fy2025": gpm25,
            "net_margin_fy2025": npm25,
            "debt_to_equity_fy2025": de25,
            "current_ratio_fy2025": cr25,
            # Period-agnostic aliases for multi-company reports.
            "revenue_current": rev25,
            "revenue_prior": rev24,
            "net_income_current": ni25,
            "net_income_prior": ni24,
            "revenue_growth_current": growth,
            "gross_margin_current": gpm25,
            "net_margin_current": npm25,
            "debt_to_equity_current": de25,
            "current_ratio_current": cr25,
        },
    }
