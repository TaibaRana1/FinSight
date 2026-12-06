"""Canonical metric dictionary for Cause Identification Phase 1.

Only metrics present in Stage B (or explicit unsupported entries) are listed.
Aliases map analyst language to a single standardized_metric_name — they do not
merge distinct accounting concepts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class MetricSpec:
    canonical: str
    display_name: str
    statement_family: str  # income_statement | balance_sheet | cash_flow
    stage_b_supported: bool
    aliases: tuple[str, ...] = ()
    notes: str = ""


# Phase 1 prioritized metrics that exist in Stage B.
PHASE1_METRICS: tuple[MetricSpec, ...] = (
    MetricSpec("revenue", "Revenue", "income_statement", True, ("sales", "turnover")),
    MetricSpec("cost_of_sales", "Cost of sales", "income_statement", True, ("cogs", "cost_of_goods_sold")),
    MetricSpec("gross_profit", "Gross profit", "income_statement", True),
    MetricSpec(
        "administrative_expenses",
        "Administrative expenses",
        "income_statement",
        True,
        ("admin_expenses", "administrative_expense"),
    ),
    MetricSpec(
        "finance_cost",
        "Finance costs",
        "income_statement",
        True,
        ("finance_costs", "interest_expense", "finance_expense"),
    ),
    MetricSpec("operating_profit", "Operating profit", "income_statement", True, ("ebit",)),
    MetricSpec(
        "profit_after_tax",
        "Net profit",
        "income_statement",
        True,
        ("net_profit", "profit_for_the_year", "pat"),
        notes="Alias for net profit; do not conflate with profit_before_tax.",
    ),
    MetricSpec("trade_receivables", "Trade receivables", "balance_sheet", True, ("receivables", "trade_debtors")),
    MetricSpec("inventory", "Inventory", "balance_sheet", True, ("inventories", "stock")),
    MetricSpec(
        "cash_and_cash_equivalents",
        "Cash and cash equivalents",
        "balance_sheet",
        True,
        ("cash", "cash_equivalents"),
    ),
    MetricSpec("current_assets", "Current assets", "balance_sheet", True),
    MetricSpec("current_liabilities", "Current liabilities", "balance_sheet", True),
    MetricSpec(
        "short_term_borrowings",
        "Short-term borrowings",
        "balance_sheet",
        True,
        ("short_term_debt", "current_borrowings"),
        notes="Debt component; total_debt is not a Stage B metric.",
    ),
    MetricSpec(
        "long_term_borrowings",
        "Long-term borrowings",
        "balance_sheet",
        True,
        ("long_term_debt", "non_current_borrowings", "ltd"),
        notes="Debt component; total_debt is not a Stage B metric.",
    ),
    MetricSpec(
        "operating_cash_flow",
        "Operating cash flow",
        "cash_flow",
        True,
        ("ocf", "cash_from_operations", "net_cash_from_operating_activities"),
    ),
)

# Explicitly unsupported / out of Phase 1 scope (documented, never invented).
UNSUPPORTED_METRICS: tuple[MetricSpec, ...] = (
    MetricSpec(
        "trade_payables",
        "Trade payables",
        "balance_sheet",
        False,
        ("accounts_payable", "payables"),
        notes="Absent from Stage B standardized schema.",
    ),
    MetricSpec(
        "selling_expenses",
        "Selling expenses",
        "income_statement",
        False,
        ("selling_and_distribution",),
        notes="No separate selling line; distribution_cost exists but is not in Phase 1 priority set.",
    ),
    MetricSpec(
        "total_debt",
        "Total debt",
        "balance_sheet",
        False,
        ("total_borrowings",),
        notes="Not in Stage B. Use short_term_borrowings and long_term_borrowings separately; do not silently sum.",
    ),
)

_BY_CANONICAL: dict[str, MetricSpec] = {m.canonical: m for m in PHASE1_METRICS}
_ALIAS_TO_CANONICAL: dict[str, str] = {}
for m in PHASE1_METRICS:
    _ALIAS_TO_CANONICAL[m.canonical.lower()] = m.canonical
    for a in m.aliases:
        _ALIAS_TO_CANONICAL[a.lower()] = m.canonical
for m in UNSUPPORTED_METRICS:
    _ALIAS_TO_CANONICAL[m.canonical.lower()] = m.canonical
    for a in m.aliases:
        _ALIAS_TO_CANONICAL[a.lower()] = m.canonical


def resolve_canonical(name: str) -> str | None:
    """Map alias or canonical name to Stage B standardized name (or unsupported key)."""
    if not name:
        return None
    return _ALIAS_TO_CANONICAL.get(name.strip().lower())


def phase1_canonical_names() -> tuple[str, ...]:
    return tuple(m.canonical for m in PHASE1_METRICS)


def is_stage_b_supported(canonical: str) -> bool:
    spec = _BY_CANONICAL.get(canonical) or next(
        (u for u in UNSUPPORTED_METRICS if u.canonical == canonical), None
    )
    return bool(spec and spec.stage_b_supported)


def metric_dictionary_payload() -> Mapping[str, object]:
    return {
        "phase1_supported": [
            {
                "canonical": m.canonical,
                "display_name": m.display_name,
                "statement_family": m.statement_family,
                "aliases": list(m.aliases),
                "notes": m.notes,
            }
            for m in PHASE1_METRICS
        ],
        "unsupported": [
            {
                "canonical": m.canonical,
                "display_name": m.display_name,
                "statement_family": m.statement_family,
                "aliases": list(m.aliases),
                "notes": m.notes,
            }
            for m in UNSUPPORTED_METRICS
        ],
    }


# Default reporting-basis tracks for Tier A (data readiness audit).
DEFAULT_COMPANY_TRACKS: dict[str, str] = {
    "FCCL": "separate",
    "KML": "separate",
    "KOHC": "separate",
    "KTML": "separate",
    "MLCF": "consolidated",
    "NCL": "consolidated",
    "NML": "consolidated",
    "SFL": "unconsolidated",
}

TIER_A_COMPANIES: tuple[str, ...] = tuple(DEFAULT_COMPANY_TRACKS.keys())
OPTIONAL_COMPANIES: tuple[str, ...] = ("ATRL", "FATIMA", "SEARL")
ALLOWED_BASES: frozenset[str] = frozenset({"separate", "consolidated", "unconsolidated"})
