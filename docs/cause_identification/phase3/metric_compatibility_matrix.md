# 4. Metric Compatibility Matrix

| Metric | Role in Phase 3 | Contribution treatment when anomalous/watch |
|---|---|---|
| gross_profit | Identity target (complete) | DIRECT if GP=Rev+COS reconciles |
| operating_profit | Identity target (partial) | PARTIAL via GP+Admin |
| profit_after_tax | Identity target (partial) | PARTIAL via OP+Finance |
| revenue | GP component only | ASSOCIATIVE_ONLY |
| cost_of_sales | GP component only | ASSOCIATIVE_ONLY |
| administrative_expenses | OP component only | ASSOCIATIVE_ONLY |
| finance_cost | PAT component only | ASSOCIATIVE_ONLY |
| operating_cash_flow | No identity | NOT_SUPPORTED |
| current_assets | No identity | NOT_SUPPORTED |
| trade_receivables | No identity | ASSOCIATIVE_ONLY |
| inventory | No identity | ASSOCIATIVE_ONLY |
| cash_and_cash_equivalents | No identity | ASSOCIATIVE_ONLY |
| current_liabilities | No identity | ASSOCIATIVE_ONLY |
| short_term_borrowings | No identity | ASSOCIATIVE_ONLY |
| long_term_borrowings | No identity | ASSOCIATIVE_ONLY |

All analyses require matching reporting basis and PKR `analysis_value_pkr` units from Phase 1.
