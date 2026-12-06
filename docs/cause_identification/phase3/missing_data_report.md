# 9. Missing Data Report

| Gap | Impact |
|---|---|
| `distribution_cost` / other opex / other income not in Phase 3 15-metric set | OP identity cannot be complete |
| Tax / PBT lines not in set | PAT identity cannot be complete |
| `trade_payables` absent from Stage B | OCF/WC bridge impossible |
| KML `cost_of_sales` insufficient history | GP identity INSUFFICIENT_DATA for that anomaly |
| KOHC missing admin / receivables | Limits OP partial and AR-associative coverage |

Missing values are **never** replaced with zero.
