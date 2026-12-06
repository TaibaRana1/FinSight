# 2. Accounting Identity Registry

**Version:** `phase3_identity_registry_v1`  
**Artifact:** `data/cause_identification/phase3/accounting_identity_registry.json`

## Stage B sign convention ( empirically verified)

`cost_of_sales`, `administrative_expenses`, and `finance_cost` are stored as **negative** expenses. Therefore:

`gross_profit = revenue + cost_of_sales` (exact on Tier A when all three present)

Equivalent display form: Gross Profit = Revenue − |Cost of Sales|.

## Registered identities

| ID | Target | Completeness | Formula (Stage B signed) |
|---|---|---|---|
| `GP_REV_COS_V1` | gross_profit | **complete** | GP = Rev + COS |
| `OP_GP_ADMIN_PARTIAL_V1` | operating_profit | **partial** | OP ≈ GP + Admin (missing opex/income) |
| `PAT_OP_FINANCE_PARTIAL_V1` | profit_after_tax | **partial** | PAT ≈ OP + Finance (missing tax/other) |
| `OCF_UNSUPPORTED_V1` | operating_cash_flow | unsupported | No OCF bridge in 15-metric set |
| `BS_CA_UNSUPPORTED_V1` | current_assets | unsupported | CA ≠ AR+Inv+Cash |

## Missing-component rule

Never impute missing line items as zero.

## Rounding tolerance (complete identities)

Absolute 1.0 PKR or relative 1e-9 × scale.
