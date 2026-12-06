"""Deterministic metric+direction → potential impact interpretation rules.

Implications are potential only — never proven causation.
Direction is evaluated with metric financial meaning (increase ≠ always adverse).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .impact_categories import (
    CAT_INVENTORY,
    CAT_LEVERAGE,
    CAT_LEVERAGE_RELIEF,
    CAT_LIQUIDITY,
    CAT_LIQUIDITY_RELIEF,
    CAT_OPEX,
    CAT_PROFITABILITY,
    CAT_PROFITABILITY_RELIEF,
    CAT_RECEIVABLES,
    CAT_REVENUE,
    CAT_WORKING_CAPITAL,
)


@dataclass(frozen=True)
class ImpactRule:
    rule_id: str
    metric: str
    direction: str  # INCREASE | DECREASE
    category: str
    implication_template: str
    requires_context_metric_decrease: str | None = None
    # If set, only fire when another same company-year anomaly/change shows that metric decreasing
    notes: str = ""


# Primary single-metric rules (potential implications).
IMPACT_RULES: tuple[ImpactRule, ...] = (
    # Revenue
    ImpactRule(
        "IMP_REV_DEC_V1",
        "revenue",
        "DECREASE",
        CAT_REVENUE,
        (
            "A decline in revenue may indicate revenue deterioration and potential pressure "
            "on top-line capacity to support profits and cash generation. This is a potential "
            "implication, not proof of lost customers or market failure."
        ),
    ),
    ImpactRule(
        "IMP_REV_INC_V1",
        "revenue",
        "INCREASE",
        CAT_PROFITABILITY_RELIEF,
        (
            "An increase in revenue may indicate stronger top-line activity, which can relieve "
            "profitability pressure if costs do not rise proportionally. Cost behavior is not "
            "assumed from this movement alone."
        ),
    ),
    # Cost of sales / admin (operating cost pressure)
    ImpactRule(
        "IMP_COS_INC_V1",
        "cost_of_sales",
        "INCREASE",
        CAT_OPEX,
        (
            "An increase in cost of sales (more negative / larger cost magnitude depending on "
            "signed convention) may indicate operating cost pressure and potential gross-margin "
            "compression. Interpret alongside revenue; this is not proof of inefficiency."
        ),
        notes="Signed COS values are typically negative; INCREASE means algebraically larger "
        "(less negative or toward zero may also appear as DECREASE — direction comes from Phase 2).",
    ),
    ImpactRule(
        "IMP_COS_DEC_V1",
        "cost_of_sales",
        "DECREASE",
        CAT_PROFITABILITY_RELIEF,
        (
            "A decrease in cost of sales may relieve gross-margin pressure if revenue is stable "
            "or rising. This does not prove improved operational efficiency."
        ),
    ),
    ImpactRule(
        "IMP_ADMIN_INC_V1",
        "administrative_expenses",
        "INCREASE",
        CAT_OPEX,
        (
            "Rising administrative expenses may indicate operating cost pressure and potential "
            "margin pressure. This is a potential implication only."
        ),
    ),
    ImpactRule(
        "IMP_ADMIN_DEC_V1",
        "administrative_expenses",
        "DECREASE",
        CAT_PROFITABILITY_RELIEF,
        (
            "A decline in administrative expenses may relieve operating-cost pressure. "
            "Underlying drivers are not established by this movement alone."
        ),
    ),
    # Profit metrics
    ImpactRule(
        "IMP_GP_DEC_V1",
        "gross_profit",
        "DECREASE",
        CAT_PROFITABILITY,
        (
            "A decline in gross profit may indicate profitability and margin pressure at the "
            "gross level. Component contributions (if any) explain composition, not external cause."
        ),
    ),
    ImpactRule(
        "IMP_GP_INC_V1",
        "gross_profit",
        "INCREASE",
        CAT_PROFITABILITY_RELIEF,
        (
            "An increase in gross profit may indicate relief of gross-margin pressure. "
            "This does not prove sustainable margin improvement."
        ),
    ),
    ImpactRule(
        "IMP_OP_DEC_V1",
        "operating_profit",
        "DECREASE",
        CAT_PROFITABILITY,
        (
            "A decline in operating profit may indicate profitability and operating-margin pressure. "
            "Partial accounting bridges, if present, remain incomplete explanations."
        ),
    ),
    ImpactRule(
        "IMP_OP_INC_V1",
        "operating_profit",
        "INCREASE",
        CAT_PROFITABILITY_RELIEF,
        (
            "An increase in operating profit may relieve operating profitability pressure. "
            "Not proof of durable earnings quality."
        ),
    ),
    ImpactRule(
        "IMP_PAT_DEC_V1",
        "profit_after_tax",
        "DECREASE",
        CAT_PROFITABILITY,
        (
            "A decline in profit after tax may indicate bottom-line profitability pressure. "
            "Tax and non-operating items are not inferred when absent."
        ),
    ),
    ImpactRule(
        "IMP_PAT_INC_V1",
        "profit_after_tax",
        "INCREASE",
        CAT_PROFITABILITY_RELIEF,
        (
            "An increase in profit after tax may indicate relief of bottom-line profitability "
            "pressure. Cash conversion is not assumed."
        ),
    ),
    # OCF / cash
    ImpactRule(
        "IMP_OCF_DEC_V1",
        "operating_cash_flow",
        "DECREASE",
        CAT_LIQUIDITY,
        (
            "A decline in operating cash flow may indicate liquidity and cash-flow pressure. "
            "Related working-capital movements, if associated historically, provide context only "
            "and do not prove causation."
        ),
    ),
    ImpactRule(
        "IMP_OCF_INC_V1",
        "operating_cash_flow",
        "INCREASE",
        CAT_LIQUIDITY_RELIEF,
        (
            "An increase in operating cash flow may relieve near-term liquidity pressure. "
            "Sustainability is not established by a single-year movement."
        ),
    ),
    ImpactRule(
        "IMP_CASH_DEC_V1",
        "cash_and_cash_equivalents",
        "DECREASE",
        CAT_LIQUIDITY,
        (
            "A decline in cash and cash equivalents may indicate reduced liquidity buffer. "
            "Uses of cash are not inferred without supporting lines."
        ),
    ),
    ImpactRule(
        "IMP_CASH_INC_V1",
        "cash_and_cash_equivalents",
        "INCREASE",
        CAT_LIQUIDITY_RELIEF,
        (
            "An increase in cash and cash equivalents may strengthen the liquidity buffer. "
            "Source of cash (operations vs financing) is not assumed here."
        ),
    ),
    ImpactRule(
        "IMP_CL_INC_V1",
        "current_liabilities",
        "INCREASE",
        CAT_LIQUIDITY,
        (
            "An increase in current liabilities may indicate near-term liquidity and working-capital "
            "funding pressure. Composition of liabilities is not invented."
        ),
    ),
    ImpactRule(
        "IMP_CL_DEC_V1",
        "current_liabilities",
        "DECREASE",
        CAT_LIQUIDITY_RELIEF,
        (
            "A decrease in current liabilities may relieve near-term liquidity claims. "
            "Whether this reflects repayment or reclassification is not established here."
        ),
    ),
    ImpactRule(
        "IMP_CA_DEC_V1",
        "current_assets",
        "DECREASE",
        CAT_LIQUIDITY,
        (
            "A decline in current assets may indicate reduced short-term resource buffer and "
            "potential liquidity pressure. Asset mix is not assumed."
        ),
    ),
    ImpactRule(
        "IMP_CA_INC_V1",
        "current_assets",
        "INCREASE",
        CAT_WORKING_CAPITAL,
        (
            "An increase in current assets may indicate higher working-capital absorption. "
            "Whether this supports growth or ties up cash depends on composition (not assumed)."
        ),
    ),
    # Receivables
    ImpactRule(
        "IMP_AR_INC_V1",
        "trade_receivables",
        "INCREASE",
        CAT_RECEIVABLES,
        (
            "An increase in trade receivables may indicate slower customer collections and "
            "potential pressure on operating cash flow. This is a potential implication only; "
            "it does not establish customer non-payment as a proven fact."
        ),
    ),
    ImpactRule(
        "IMP_AR_DEC_V1",
        "trade_receivables",
        "DECREASE",
        CAT_WORKING_CAPITAL,
        (
            "A decrease in trade receivables may indicate faster collections or lower credit sales, "
            "which can relieve working-capital absorption. Driver is not proven here."
        ),
    ),
    # Inventory — plain increase; stronger with revenue decline context
    ImpactRule(
        "IMP_INV_INC_V1",
        "inventory",
        "INCREASE",
        CAT_INVENTORY,
        (
            "An increase in inventory may indicate inventory accumulation and potential turnover "
            "pressure, which can absorb working capital. This does not prove obsolescence."
        ),
    ),
    ImpactRule(
        "IMP_INV_INC_REV_DEC_V1",
        "inventory",
        "INCREASE",
        CAT_INVENTORY,
        (
            "Inventory increased while revenue declined in the same company-year. This pattern "
            "may indicate inventory accumulation or slower turnover alongside top-line weakness. "
            "Association across metrics is contextual, not causal proof."
        ),
        requires_context_metric_decrease="revenue",
    ),
    ImpactRule(
        "IMP_INV_DEC_V1",
        "inventory",
        "DECREASE",
        CAT_WORKING_CAPITAL,
        (
            "A decrease in inventory may release working capital if sales are sustained. "
            "Stock-out risk is not assessed here."
        ),
    ),
    # Debt / finance
    ImpactRule(
        "IMP_STB_INC_V1",
        "short_term_borrowings",
        "INCREASE",
        CAT_LEVERAGE,
        (
            "An increase in short-term borrowings may indicate higher near-term leverage and "
            "potential interest-payment / refinancing pressure. Purpose of borrowing is not assumed."
        ),
    ),
    ImpactRule(
        "IMP_STB_DEC_V1",
        "short_term_borrowings",
        "DECREASE",
        CAT_LEVERAGE_RELIEF,
        (
            "A decrease in short-term borrowings may relieve near-term leverage exposure. "
            "Replacement with other liabilities is not assumed."
        ),
    ),
    ImpactRule(
        "IMP_LTB_INC_V1",
        "long_term_borrowings",
        "INCREASE",
        CAT_LEVERAGE,
        (
            "An increase in long-term borrowings may indicate higher leverage and potential "
            "future interest-payment pressure. This is not proof of distress."
        ),
    ),
    ImpactRule(
        "IMP_LTB_DEC_V1",
        "long_term_borrowings",
        "DECREASE",
        CAT_LEVERAGE_RELIEF,
        (
            "A decrease in long-term borrowings may relieve leverage exposure. "
            "Refinancing into short-term debt is not assumed without evidence."
        ),
    ),
    ImpactRule(
        "IMP_FIN_INC_V1",
        "finance_cost",
        "INCREASE",
        CAT_LEVERAGE,
        (
            "An increase in finance cost may indicate higher interest burden and potential "
            "leverage-related profitability pressure. Debt balance changes are not invented."
        ),
    ),
    ImpactRule(
        "IMP_FIN_DEC_V1",
        "finance_cost",
        "DECREASE",
        CAT_LEVERAGE_RELIEF,
        (
            "A decrease in finance cost may relieve interest-burden pressure. "
            "Rate vs principal drivers are not separated here."
        ),
    ),
)


def rules_for(metric: str, direction: str) -> list[ImpactRule]:
    d = (direction or "").upper()
    return [r for r in IMPACT_RULES if r.metric == metric and r.direction == d]


def context_metric_decreased(
    *,
    company_id: str,
    reporting_basis: str,
    financial_year: int,
    metric: str,
    peer_explanations: list[dict[str, Any]],
) -> bool:
    for e in peer_explanations:
        if e.get("company_id") != company_id:
            continue
        if e.get("reporting_basis") != reporting_basis:
            continue
        if int(e.get("financial_year") or -1) != int(financial_year):
            continue
        if e.get("target_metric") != metric:
            continue
        if (e.get("change_direction") or "").upper() == "DECREASE":
            return True
    return False
