"""Versioned cross-statement relationship registry for Cause Identification Phase 4."""

from __future__ import annotations

from dataclasses import asdict, dataclass


REGISTRY_VERSION = "phase4_relationship_registry_v1"


@dataclass(frozen=True)
class RelationshipSpec:
    relationship_id: str
    name: str
    metric_a: str  # primary / left
    metric_b: str  # related / right
    family: str  # wc_cash | revenue_ar | debt_finance | liquidity | profit_cash
    expected_pattern: str
    # How to interpret "supportive" directional pair for the hypothesis
    # support_mode:
    #   inverse_burden: A increase (level up) with B cash-like decrease
    #   both_burden_up: A debt up and B finance burden up (expense more negative)
    #   relative_growth: both up and |pct_a| compared to |pct_b|
    #   joint_liquidity: co-movement of CA and CL
    #   divergence: profit vs OCF opposite directions
    support_mode: str
    acceptable_interpretation: str
    forbidden_interpretation: str
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


RELATIONSHIPS: tuple[RelationshipSpec, ...] = (
    RelationshipSpec(
        relationship_id="REL_AR_OCF_V1",
        name="Trade receivables and operating cash flow",
        metric_a="trade_receivables",
        metric_b="operating_cash_flow",
        family="wc_cash",
        expected_pattern="Receivables increase with OCF decrease (or reverse)",
        support_mode="inverse_wc",
        acceptable_interpretation=(
            "Trade receivables increased while operating cash flow declined. "
            "This pattern is consistent with possible collection pressure."
        ),
        forbidden_interpretation=(
            "Customers failed to pay their bills, causing the cash-flow decline."
        ),
        notes="Not a complete cash-flow reconciliation; no DIRECT_MATHEMATICAL claim.",
    ),
    RelationshipSpec(
        relationship_id="REL_INV_OCF_V1",
        name="Inventory and operating cash flow",
        metric_a="inventory",
        metric_b="operating_cash_flow",
        family="wc_cash",
        expected_pattern="Inventory increase with OCF decrease (or reverse)",
        support_mode="inverse_wc",
        acceptable_interpretation=(
            "Inventory increased while operating cash flow declined. "
            "This pattern is consistent with possible working-capital pressure."
        ),
        forbidden_interpretation="Inventory accumulation proves unsold stock caused the OCF decline.",
    ),
    RelationshipSpec(
        relationship_id="REL_REV_AR_V1",
        name="Revenue and trade receivables",
        metric_a="revenue",
        metric_b="trade_receivables",
        family="revenue_ar",
        expected_pattern="Receivables growth exceeds revenue growth when both increase",
        support_mode="relative_growth",
        acceptable_interpretation=(
            "Receivables grew faster than revenue. This may indicate collection lag relative to sales, "
            "but does not prove delayed customer payments."
        ),
        forbidden_interpretation="Customers delayed payments.",
    ),
    RelationshipSpec(
        relationship_id="REL_STB_FINANCE_V1",
        name="Short-term borrowings and finance costs",
        metric_a="short_term_borrowings",
        metric_b="finance_cost",
        family="debt_finance",
        expected_pattern="Borrowings and finance-cost burden move together",
        support_mode="debt_finance",
        acceptable_interpretation=(
            "Finance costs increased alongside short-term borrowings. "
            "The movements are directionally consistent with increased financing pressure."
        ),
        forbidden_interpretation=(
            "Short-term borrowing definitively caused higher finance costs."
        ),
        notes="No effective interest rate without average debt balances.",
    ),
    RelationshipSpec(
        relationship_id="REL_LTB_FINANCE_V1",
        name="Long-term borrowings and finance costs",
        metric_a="long_term_borrowings",
        metric_b="finance_cost",
        family="debt_finance",
        expected_pattern="Borrowings and finance-cost burden move together",
        support_mode="debt_finance",
        acceptable_interpretation=(
            "Finance costs moved alongside long-term borrowings in a directionally consistent way."
        ),
        forbidden_interpretation="Long-term debt definitively caused the finance-cost change.",
    ),
    RelationshipSpec(
        relationship_id="REL_CA_CL_V1",
        name="Current assets and current liabilities",
        metric_a="current_assets",
        metric_b="current_liabilities",
        family="liquidity",
        expected_pattern="Joint short-term position movement",
        support_mode="joint_liquidity",
        acceptable_interpretation=(
            "Current assets and current liabilities moved in a way that may affect short-term "
            "financial position; available totals alone do not establish liquidity problems."
        ),
        forbidden_interpretation="The company has a liquidity crisis.",
    ),
    RelationshipSpec(
        relationship_id="REL_OP_OCF_V1",
        name="Operating profit and operating cash flow",
        metric_a="operating_profit",
        metric_b="operating_cash_flow",
        family="profit_cash",
        expected_pattern="Directional divergence between profit and OCF",
        support_mode="divergence",
        acceptable_interpretation=(
            "Operating profit and operating cash flow moved in opposite directions. "
            "Divergence alone does not establish earnings manipulation."
        ),
        forbidden_interpretation="The company manipulated earnings.",
    ),
    RelationshipSpec(
        relationship_id="REL_PAT_OCF_V1",
        name="Profit after tax and operating cash flow",
        metric_a="profit_after_tax",
        metric_b="operating_cash_flow",
        family="profit_cash",
        expected_pattern="Directional divergence between PAT and OCF",
        support_mode="divergence",
        acceptable_interpretation=(
            "Profit after tax and operating cash flow diverged directionally. "
            "This is a relationship signal, not proof of fraud."
        ),
        forbidden_interpretation="Accounting fraud is proven by profit–cash divergence.",
    ),
)


def get_relationship(relationship_id: str) -> RelationshipSpec:
    for r in RELATIONSHIPS:
        if r.relationship_id == relationship_id:
            return r
    raise KeyError(relationship_id)


def registry_payload() -> dict:
    return {
        "registry_version": REGISTRY_VERSION,
        "note": (
            "Cross-statement relationships are not complete cash-flow reconciliations. "
            "Correlation/co-movement is never presented as proven causation."
        ),
        "relationships": [r.to_dict() for r in RELATIONSHIPS],
    }
