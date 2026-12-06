# 4. Metric-Specific Detection Configuration

Source: `scripts/cause_identification/phase2/metric_detection_config.py`  
Artifact: `data/cause_identification/phase2/metric_detection_config.json`

| Metric | Primary | Watch \|M\| | Anomaly \|M\| | Notes |
|---|---|---:|---:|---|
| revenue | pct | 2.0 | 3.5 | Stats ≠ favorability |
| cost_of_sales | pct | 2.0 | 3.5 | |
| gross_profit | pct | 2.0 | 3.5 | |
| administrative_expenses | pct | 2.0 | 3.5 | |
| finance_cost | pct | 1.8 | 3.0 | More sensitive; interpretation separate |
| operating_profit | pct→abs | 2.0 | 3.5 | Negatives common |
| profit_after_tax | pct→abs | 2.0 | 3.5 | |
| trade_receivables | pct | 2.5 | 4.0 | Volatile BS |
| inventory | pct | 2.5 | 4.0 | Volatile BS |
| cash_and_cash_equivalents | pct | 2.5 | 4.0 | Volatile |
| current_assets | pct | 2.5 | 4.0 | |
| current_liabilities | pct | 2.5 | 4.0 | |
| short_term_borrowings | pct | 2.5 | 4.0 | |
| long_term_borrowings | pct | 2.5 | 4.0 | |
| operating_cash_flow | pct→abs | 2.2 | 3.5 | Signed CF |

Interpretation notes are attached to outputs but **do not** drive classification.
