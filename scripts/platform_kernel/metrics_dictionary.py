"""Central metric definitions for documentation and envelope mapping.

This is NOT a second calculation engine. Mid-2 continues to compute ratios in
`FinSight Final iteration/data_processing/metrics.py`. Definitions here must
match Phase 1 audited SYS formulas (TotalLiabilities / Equity for D/E).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class MetricDefinition:
    metric_id: str
    display_name: str
    description: str
    formula: str
    unit: str
    currency: str | None
    accounting_basis_notes: str
    numerator: str | None
    denominator: str | None
    missing_value_policy: str
    zero_denominator_policy: str
    mid2_metric_key: str | None = None
    aliases: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# SYS Mid-2 Trust pipeline metrics (and closely related statement fields).
SYS_TRUST_METRICS: tuple[MetricDefinition, ...] = (
    MetricDefinition(
        metric_id="revenue",
        display_name="Revenue",
        description="Consolidated revenue from the statement of profit or loss.",
        formula="Source fact (not computed)",
        unit="PKR",
        currency="PKR",
        accounting_basis_notes="Working FY2024 figures follow AR2025 restated comparatives unless value_basis=original.",
        numerator=None,
        denominator=None,
        missing_value_policy="Omit metric; never invent.",
        zero_denominator_policy="N/A (source fact)",
        mid2_metric_key="Revenue",
        aliases=("sales",),
    ),
    MetricDefinition(
        metric_id="gross_profit_margin",
        display_name="Gross Profit Margin",
        description="Gross profit as a percentage of revenue.",
        formula="GrossProfit / Revenue * 100",
        unit="percent",
        currency=None,
        accounting_basis_notes="Same basis as GrossProfit and Revenue inputs.",
        numerator="GrossProfit",
        denominator="Revenue",
        missing_value_policy="Unavailable if either input missing.",
        zero_denominator_policy="Undefined when Revenue == 0; do not compute.",
        mid2_metric_key="GrossProfitMargin",
    ),
    MetricDefinition(
        metric_id="net_profit_margin",
        display_name="Net Profit Margin",
        description="Net income as a percentage of revenue.",
        formula="NetIncome / Revenue * 100",
        unit="percent",
        currency=None,
        accounting_basis_notes="Same basis as NetIncome and Revenue inputs.",
        numerator="NetIncome",
        denominator="Revenue",
        missing_value_policy="Unavailable if either input missing.",
        zero_denominator_policy="Undefined when Revenue == 0; do not compute.",
        mid2_metric_key="NetProfitMargin",
    ),
    MetricDefinition(
        metric_id="debt_to_equity_total_liabilities",
        display_name="Debt-to-Equity (Total Liabilities / Equity)",
        description=(
            "FinSight Mid-2 audited definition: total liabilities divided by "
            "shareholders' equity. NOT interest-bearing-debt / equity."
        ),
        formula="TotalLiabilities / TotalEquity",
        unit="ratio",
        currency=None,
        accounting_basis_notes="Preserve Phase 1 definition; do not silently rename.",
        numerator="TotalLiabilities",
        denominator="TotalEquity",
        missing_value_policy="Unavailable if either input missing.",
        zero_denominator_policy="Undefined when TotalEquity == 0; do not compute.",
        mid2_metric_key="DebtToEquity",
        aliases=("DebtToEquity", "debt_to_equity"),
    ),
    MetricDefinition(
        metric_id="current_ratio",
        display_name="Current Ratio",
        description="Current assets divided by current liabilities.",
        formula="CurrentAssets / CurrentLiabilities",
        unit="ratio",
        currency=None,
        accounting_basis_notes="Same basis as balance-sheet inputs.",
        numerator="CurrentAssets",
        denominator="CurrentLiabilities",
        missing_value_policy="Unavailable if either input missing.",
        zero_denominator_policy="Undefined when CurrentLiabilities == 0; do not compute.",
        mid2_metric_key="CurrentRatio",
    ),
    MetricDefinition(
        metric_id="revenue_growth",
        display_name="Revenue Growth",
        description="Year-over-year revenue growth using abs(previous) denominator convention.",
        formula="(FY2025 Revenue - FY2024 Revenue) / abs(FY2024 Revenue) * 100",
        unit="percent",
        currency=None,
        accounting_basis_notes="FY2024 working comparative is restated unless dual-basis original is requested.",
        numerator="FY2025 Revenue - FY2024 Revenue",
        denominator="abs(FY2024 Revenue)",
        missing_value_policy="Unavailable if either period missing.",
        zero_denominator_policy="Undefined when FY2024 Revenue == 0; do not compute.",
        mid2_metric_key="RevenueGrowth",
    ),
    MetricDefinition(
        metric_id="net_income",
        display_name="Net Income",
        description="Profit for the year (source fact).",
        formula="Source fact (not computed)",
        unit="PKR",
        currency="PKR",
        accounting_basis_notes="Restated working FY2024 unless value_basis=original.",
        numerator=None,
        denominator=None,
        missing_value_policy="Omit; never invent.",
        zero_denominator_policy="N/A",
        mid2_metric_key="NetIncome",
    ),
)

_BY_ID = {m.metric_id: m for m in SYS_TRUST_METRICS}
_BY_MID2_KEY = {
    m.mid2_metric_key: m for m in SYS_TRUST_METRICS if m.mid2_metric_key
}
for m in SYS_TRUST_METRICS:
    for alias in m.aliases:
        _BY_MID2_KEY.setdefault(alias, m)


def get_metric(metric_id: str) -> MetricDefinition | None:
    return _BY_ID.get(metric_id)


def resolve_mid2_metric(mid2_key: str | None) -> MetricDefinition | None:
    if not mid2_key:
        return None
    return _BY_MID2_KEY.get(mid2_key)


def list_metrics() -> list[dict[str, Any]]:
    return [m.to_dict() for m in SYS_TRUST_METRICS]
