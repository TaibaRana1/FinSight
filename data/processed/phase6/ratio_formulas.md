# Phase 6 ratio formulas

- **gross_profit_margin**: `gross_profit / revenue`
- **operating_profit_margin**: `operating_profit / revenue`
- **net_profit_margin**: `profit_after_tax / revenue`
- **current_ratio**: `current_assets / current_liabilities`
- **quick_ratio**: `(current_assets - inventory) / current_liabilities`
- **debt_to_equity**: `total_interest_bearing_debt / equity  (total_interest_bearing_debt = long_term_borrowings + short_term_borrowings; falls back to total_liabilities / equity when both borrowing lines absent but total_liabilities present)`
- **asset_turnover**: `revenue / total_assets`
- **operating_cash_flow_to_net_profit**: `operating_cash_flow / profit_after_tax`

## Missing-input policy

- If any required input lacks an available absolute-PKR analysis value, `calculation_status=unavailable` and `ratio_value` is left blank.
- Zero denominators yield `invalid_denominator`.
- No imputed or invented inputs.
