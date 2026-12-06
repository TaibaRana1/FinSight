# 2. Relationship Registry

**Version:** `phase4_relationship_registry_v1`  
**Artifact:** `data/cause_identification/phase4/relationship_registry.json`

| ID | Metrics | Mode |
|---|---|---|
| REL_AR_OCF_V1 | trade_receivables ↔ operating_cash_flow | inverse_wc |
| REL_INV_OCF_V1 | inventory ↔ operating_cash_flow | inverse_wc |
| REL_REV_AR_V1 | revenue ↔ trade_receivables | relative_growth |
| REL_STB_FINANCE_V1 | short_term_borrowings ↔ finance_cost | debt_finance |
| REL_LTB_FINANCE_V1 | long_term_borrowings ↔ finance_cost | debt_finance |
| REL_CA_CL_V1 | current_assets ↔ current_liabilities | joint_liquidity |
| REL_OP_OCF_V1 | operating_profit ↔ operating_cash_flow | divergence |
| REL_PAT_OCF_V1 | profit_after_tax ↔ operating_cash_flow | divergence |

Each entry stores acceptable vs forbidden interpretation language.
