"""Versioned accounting identity registry for Phase 3 contribution analysis.

Stage B sign convention (verified on Tier A observations):
- revenue, gross_profit, operating_profit: typically non-negative levels
- cost_of_sales, administrative_expenses, finance_cost: stored as **negative** expenses

Therefore the exact gross-profit identity under Stage B signed values is:

    gross_profit = revenue + cost_of_sales

which is algebraically equivalent to revenue − |cost_of_sales| when COS < 0.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


REGISTRY_VERSION = "phase3_identity_registry_v1"

# Absolute PKR tolerance for declaring an identity reconciled.
DEFAULT_ABS_TOLERANCE = 1.0
# Relative tolerance vs max(|target|, 1).
DEFAULT_REL_TOLERANCE = 1e-9


@dataclass(frozen=True)
class ComponentSpec:
    metric: str
    # Multiplier applied to Δcomponent when forming signed contribution under the identity.
    # For signed Stage B expenses already negative, use +1 (Δexpense decreases profit when more negative).
    delta_coefficient: float
    role: str
    notes: str = ""


@dataclass(frozen=True)
class AccountingIdentity:
    identity_id: str
    name: str
    target_metric: str
    formula_display: str
    formula_stage_b_signed: str
    components: tuple[ComponentSpec, ...]
    completeness: str  # complete | partial | unsupported | associative_only
    required_metrics: tuple[str, ...]
    missing_when_absent: tuple[str, ...] = ()
    sign_convention_notes: str = ""
    reporting_basis_rule: str = "All components and target must share the same reporting_basis."
    rounding_abs_tolerance: float = DEFAULT_ABS_TOLERANCE
    rounding_rel_tolerance: float = DEFAULT_REL_TOLERANCE
    missing_component_rule: str = (
        "Missing components are never treated as zero; result is INSUFFICIENT_DATA or PARTIAL."
    )
    notes: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["components"] = [asdict(c) for c in self.components]
        return d


IDENTITIES: tuple[AccountingIdentity, ...] = (
    AccountingIdentity(
        identity_id="GP_REV_COS_V1",
        name="Gross profit bridge (revenue and cost of sales)",
        target_metric="gross_profit",
        formula_display="Gross Profit = Revenue − Cost of Sales",
        formula_stage_b_signed="gross_profit = revenue + cost_of_sales  (COS stored negative)",
        components=(
            ComponentSpec(
                "revenue",
                1.0,
                "additive_inflow",
                "Δrevenue contributes +Δrevenue to Δgross_profit",
            ),
            ComponentSpec(
                "cost_of_sales",
                1.0,
                "signed_expense",
                "COS is negative in Stage B; ΔCOS contributes +ΔCOS (more negative COS lowers GP)",
            ),
        ),
        completeness="complete",
        required_metrics=("gross_profit", "revenue", "cost_of_sales"),
        sign_convention_notes=(
            "Verified exact reconciliation on Tier A when using signed COS. "
            "Do not apply coefficient −1 to COS unless converting to positive expense magnitude first."
        ),
        notes="Primary DIRECT_MATHEMATICAL identity for Phase 3.",
    ),
    AccountingIdentity(
        identity_id="OP_GP_ADMIN_PARTIAL_V1",
        name="Operating profit partial bridge (gross profit and administrative expenses)",
        target_metric="operating_profit",
        formula_display=(
            "Operating Profit ≈ Gross Profit − Administrative Expenses − other opex + other income"
        ),
        formula_stage_b_signed=(
            "Partial proxy: operating_profit ≈ gross_profit + administrative_expenses "
            "(admin stored negative). Other opex/income not in Phase 1/2/3 15-metric set."
        ),
        components=(
            ComponentSpec("gross_profit", 1.0, "additive_inflow"),
            ComponentSpec(
                "administrative_expenses",
                1.0,
                "signed_expense",
                "Admin negative in Stage B; coefficient +1 on signed Δ",
            ),
        ),
        completeness="partial",
        required_metrics=("operating_profit", "gross_profit", "administrative_expenses"),
        missing_when_absent=(
            "distribution_cost",
            "other_expenses",
            "other_income",
            "selling_expenses",
        ),
        sign_convention_notes="Partial by construction; residual expected and must be disclosed.",
        notes=(
            "Cannot be DIRECT_MATHEMATICAL with only the 15 supported metrics. "
            "Emits PARTIAL_MATHEMATICAL when components present."
        ),
    ),
    AccountingIdentity(
        identity_id="PAT_OP_FINANCE_PARTIAL_V1",
        name="Profit after tax partial bridge (operating profit and finance costs)",
        target_metric="profit_after_tax",
        formula_display=(
            "Profit after tax ≈ Operating Profit − Finance Costs − tax − other below-OP items"
        ),
        formula_stage_b_signed=(
            "Partial proxy: profit_after_tax ≈ operating_profit + finance_cost "
            "(finance_cost stored negative). Tax and other items unavailable in 15-metric set."
        ),
        components=(
            ComponentSpec("operating_profit", 1.0, "additive_inflow"),
            ComponentSpec(
                "finance_cost",
                1.0,
                "signed_expense",
                "Finance cost negative in Stage B; coefficient +1 on signed Δ",
            ),
        ),
        completeness="partial",
        required_metrics=("profit_after_tax", "operating_profit", "finance_cost"),
        missing_when_absent=(
            "income_tax_expense",
            "profit_before_tax",
            "other_below_operating_items",
        ),
        notes="PARTIAL_MATHEMATICAL only; never claim complete PAT bridge.",
    ),
    AccountingIdentity(
        identity_id="OCF_UNSUPPORTED_V1",
        name="Operating cash flow reconciliation",
        target_metric="operating_cash_flow",
        formula_display="OCF ≠ simple function of revenue/receivables/inventory alone",
        formula_stage_b_signed="No complete OCF identity in the 15-metric Phase 3 set",
        components=(),
        completeness="unsupported",
        required_metrics=("operating_cash_flow",),
        missing_when_absent=(
            "trade_payables",
            "depreciation",
            "working_capital_bridge_lines",
            "indirect_method_adjustments",
        ),
        notes="NOT_SUPPORTED for DIRECT contribution. May be ASSOCIATIVE_ONLY vs WC metrics.",
    ),
    AccountingIdentity(
        identity_id="BS_CA_UNSUPPORTED_V1",
        name="Current assets composition",
        target_metric="current_assets",
        formula_display="Current assets ≠ receivables + inventory + cash (other CA missing)",
        formula_stage_b_signed="No complete CA identity in 15-metric set",
        components=(),
        completeness="unsupported",
        required_metrics=("current_assets",),
        missing_when_absent=("other_current_assets", "prepayments", "short_term_investments"),
        notes="NOT_SUPPORTED. Components are not interchangeable.",
    ),
)


# Metrics that are only associative (component or co-movement), not identity targets.
ASSOCIATIVE_TARGET_NOTES: dict[str, str] = {
    "revenue": "Revenue is a GP component under GP_REV_COS_V1; not a contribution target itself.",
    "cost_of_sales": "Cost of sales is a GP component under GP_REV_COS_V1; not a contribution target itself.",
    "administrative_expenses": "Admin is a partial OP component; not a contribution target itself.",
    "finance_cost": "Finance cost is a partial PAT component; not a contribution target itself.",
    "trade_receivables": "No accounting identity for Δreceivables among supported metrics.",
    "inventory": "No accounting identity for Δinventory among supported metrics.",
    "cash_and_cash_equivalents": "No cash identity among supported metrics.",
    "current_liabilities": "No CL composition identity among supported metrics.",
    "short_term_borrowings": "No debt identity / interest bridge among supported metrics.",
    "long_term_borrowings": "No debt identity / interest bridge among supported metrics.",
}


def get_identity(identity_id: str) -> AccountingIdentity:
    for ident in IDENTITIES:
        if ident.identity_id == identity_id:
            return ident
    raise KeyError(identity_id)


def identities_for_target(target_metric: str) -> list[AccountingIdentity]:
    return [i for i in IDENTITIES if i.target_metric == target_metric]


def registry_payload() -> dict:
    return {
        "registry_version": REGISTRY_VERSION,
        "sign_convention": {
            "expense_metrics_negative_in_stage_b": [
                "cost_of_sales",
                "administrative_expenses",
                "finance_cost",
            ],
            "note": (
                "Coefficients are defined on Stage B signed analysis_value_pkr deltas."
            ),
        },
        "identities": [i.to_dict() for i in IDENTITIES],
        "associative_target_notes": dict(ASSOCIATIVE_TARGET_NOTES),
    }
