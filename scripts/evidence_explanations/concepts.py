"""Financial concept maps for relating Phase 7 and Phase 8 findings."""
from __future__ import annotations

# Shared concept tokens used for overlap scoring.
P7_METRIC_CONCEPTS: dict[str, frozenset[str]] = {
    "operating_cash_flow_to_net_profit": frozenset(
        {"profit_after_tax", "operating_cash_flow", "earnings_cash_conversion"}
    ),
    "net_profit_margin": frozenset({"profit_after_tax", "revenue", "profitability"}),
    "gross_profit_margin": frozenset({"gross_profit", "revenue", "profitability"}),
    "operating_profit_margin": frozenset({"operating_profit", "revenue", "profitability"}),
    "current_ratio": frozenset({"current_assets", "current_liabilities", "liquidity"}),
    "quick_ratio": frozenset(
        {"current_assets", "inventory", "current_liabilities", "liquidity"}
    ),
    "debt_to_equity": frozenset(
        {
            "short_term_borrowings",
            "long_term_borrowings",
            "equity",
            "leverage",
            "finance_cost",
        }
    ),
    "asset_turnover": frozenset({"revenue", "total_assets", "efficiency"}),
}

P8_RULE_CONCEPTS: dict[str, frozenset[str]] = {
    "R1": frozenset({"profit_after_tax", "operating_cash_flow", "earnings_cash_conversion"}),
    "R2": frozenset({"revenue", "trade_receivables"}),
    "R3": frozenset({"inventory", "cost_of_sales"}),
    "R4": frozenset(
        {
            "finance_cost",
            "short_term_borrowings",
            "long_term_borrowings",
            "leverage",
        }
    ),
    "R5": frozenset({"capital_expenditure", "ppe"}),
    "R6": frozenset({"total_assets", "total_liabilities", "equity"}),
}

# Strong shared concepts that justify a "related" label when present.
STRONG_SHARED: frozenset[str] = frozenset(
    {
        "earnings_cash_conversion",
        "leverage",
    }
)

# Metric-level tokens that count as direct metric overlap.
METRIC_TOKENS: frozenset[str] = frozenset(
    {
        "profit_after_tax",
        "operating_cash_flow",
        "revenue",
        "trade_receivables",
        "inventory",
        "cost_of_sales",
        "finance_cost",
        "short_term_borrowings",
        "long_term_borrowings",
        "equity",
        "total_assets",
        "total_liabilities",
        "current_assets",
        "current_liabilities",
        "gross_profit",
        "operating_profit",
        "capital_expenditure",
    }
)

P8_INVESTIGATION: dict[str, str] = {
    "R1": (
        "Review working-capital movements, trade receivables, payables, inventory, "
        "and non-cash expenses to understand differences between reported earnings "
        "and operating cash generation."
    ),
    "R2": (
        "Review collection periods, credit terms, receivables aging, and customer "
        "concentration; compare with sector seasonality before inferring recognition issues."
    ),
    "R3": (
        "Review inventory valuation methods, stock accumulation, production volumes, "
        "and write-down policies."
    ),
    "R4": (
        "Review interest-rate disclosures, borrowing mix, average balances, repayment "
        "timing, and capitalized interest."
    ),
    "R5": (
        "Collect PPE, depreciation, and disposal disclosures before evaluating capex "
        "versus PPE movements."
    ),
    "R6": (
        "Recheck extracted totals against the PDF face, unit scaling, reporting basis, "
        "and statement scope (including NCI presentation)."
    ),
}

P7_INVESTIGATION: dict[str, str] = {
    "gross_profit_margin": (
        "Compare product mix, input costs, and margin disclosures with peer statements."
    ),
    "operating_profit_margin": (
        "Compare operating cost structure and one-off items with peer disclosures."
    ),
    "net_profit_margin": (
        "Compare tax, finance costs, and below-the-line items with peer disclosures."
    ),
    "current_ratio": (
        "Review current-asset composition and short-term liability timing versus peers."
    ),
    "quick_ratio": (
        "Review liquid assets versus near-term liabilities; check inventory exclusion effects."
    ),
    "debt_to_equity": (
        "Review borrowing levels, equity movements, and leverage disclosures versus peers."
    ),
    "asset_turnover": (
        "Compare revenue generation relative to asset base and peer operating intensity."
    ),
    "operating_cash_flow_to_net_profit": (
        "Review earnings quality versus cash conversion, including working-capital notes."
    ),
}


def concepts_for_p7(metric: str) -> frozenset[str]:
    return P7_METRIC_CONCEPTS.get(metric, frozenset())


def concepts_for_p8(rule_id: str) -> frozenset[str]:
    return P8_RULE_CONCEPTS.get(rule_id, frozenset())


def classify_relationship(
    *,
    company_id_1: str,
    company_id_2: str,
    year_1: str,
    year_2: str,
    basis_1: str,
    basis_2: str,
    concepts_1: frozenset[str],
    concepts_2: frozenset[str],
    id_1: str,
    id_2: str,
) -> tuple[str, str, str, str]:
    """
    Return (relationship_type, shared_concept_label, reason, supporting_metric_ids).
    """
    if company_id_1 != company_id_2:
        return (
            "not_related",
            "",
            "different_company_id",
            "",
        )
    if year_1 != year_2:
        return (
            "not_related",
            "",
            "different_financial_year",
            "",
        )
    if basis_1 != basis_2:
        return (
            "not_related",
            "",
            "reporting_basis_mismatch_never_mixed",
            "",
        )
    if not concepts_1 or not concepts_2:
        return (
            "insufficient_information",
            "",
            "missing_concept_map_for_one_or_both_findings",
            "",
        )

    shared = concepts_1 & concepts_2
    if not shared:
        return (
            "not_related",
            "",
            "same_company_year_basis_but_no_shared_financial_concept",
            "",
        )

    shared_metrics = sorted(shared & METRIC_TOKENS)
    shared_strong = sorted(shared & STRONG_SHARED)
    supporting = ";".join(sorted(shared))

    # Direct earnings-cash or leverage bridges
    if shared_strong:
        label = "+".join(shared_strong)
        return (
            "related",
            label,
            f"shared_strong_concept:{label}; findings {id_1} and {id_2}",
            supporting,
        )

    # Explicit known bridges
    if "profit_after_tax" in shared and "operating_cash_flow" in shared:
        return (
            "related",
            "profit_after_tax+operating_cash_flow",
            f"shared_PAT_and_OCF_metrics; findings {id_1} and {id_2}",
            supporting,
        )
    if {"short_term_borrowings", "long_term_borrowings"} & shared and (
        "leverage" in shared or "finance_cost" in shared or "equity" in shared
    ):
        return (
            "related",
            "borrowings_leverage",
            f"shared_borrowings_leverage_concept; findings {id_1} and {id_2}",
            supporting,
        )

    if len(shared_metrics) >= 2:
        label = "+".join(shared_metrics)
        return (
            "related",
            label,
            f"shared_multiple_metric_tokens:{label}; findings {id_1} and {id_2}",
            supporting,
        )

    if len(shared_metrics) == 1:
        m = shared_metrics[0]
        return (
            "potentially_related",
            m,
            f"single_shared_metric_token:{m}; findings {id_1} and {id_2} — not independent confirmation",
            supporting,
        )

    # Only abstract tags (profitability, liquidity, etc.)
    abstract = sorted(shared - METRIC_TOKENS - STRONG_SHARED)
    if abstract:
        label = "+".join(abstract)
        return (
            "potentially_related",
            label,
            f"shared_abstract_concept_only:{label}; weak link — not independent confirmation",
            supporting,
        )

    return (
        "not_related",
        "",
        "no_actionable_shared_concept",
        "",
    )
