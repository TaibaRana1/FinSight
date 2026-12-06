# 3. Metric Dictionary

Source of truth: `scripts/cause_identification/metric_dictionary.py`.

## Phase 1 supported (Stage B)

| Canonical | Display | Family | Aliases |
|---|---|---|---|
| `revenue` | Revenue | IS | sales, turnover |
| `cost_of_sales` | Cost of sales | IS | cogs, cost_of_goods_sold |
| `gross_profit` | Gross profit | IS | |
| `administrative_expenses` | Administrative expenses | IS | admin_expenses |
| `finance_cost` | Finance costs | IS | finance_costs, interest_expense |
| `operating_profit` | Operating profit | IS | ebit |
| `profit_after_tax` | Net profit | IS | net_profit, profit_for_the_year, pat |
| `trade_receivables` | Trade receivables | BS | receivables, trade_debtors |
| `inventory` | Inventory | BS | inventories, stock |
| `cash_and_cash_equivalents` | Cash and cash equivalents | BS | cash, cash_equivalents |
| `current_assets` | Current assets | BS | |
| `current_liabilities` | Current liabilities | BS | |
| `short_term_borrowings` | Short-term borrowings | BS | short_term_debt |
| `long_term_borrowings` | Long-term borrowings | BS | long_term_debt, ltd |
| `operating_cash_flow` | Operating cash flow | CF | ocf, cash_from_operations |

## Explicitly unsupported (never invented)

| Canonical | Reason |
|---|---|
| `trade_payables` | Absent from Stage B schema |
| `selling_expenses` | No separate selling line in Stage B |
| `total_debt` | Not a Stage B metric; use short- and long-term borrowings separately — **do not silently sum** |

Aliases resolve to a single canonical name; they do **not** merge distinct accounting concepts (e.g. PAT ≠ PBT).
