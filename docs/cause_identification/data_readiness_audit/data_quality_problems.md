# 5. Data-Quality Problems

| Problem | Severity for cause-ID | Evidence / impact |
|---|---|---|
| No `trade_payables` | HIGH for WC payables stories | Schema gap; payable-like search empty |
| No separate selling expense | MEDIUM | Use `distribution_cost` only; disclose alias |
| Sparse years for many issuers | HIGH for coverage | Only 8 companies cross-fully eligible; many selectable &lt;2 consecutive years |
| Basis fragmentation | MEDIUM | Multiple tracks per company (e.g. MLCF consol + unconsol) |
| Null analysis PKR | MEDIUM | 744 CUR rows; skip in bridges |
| CMP rows half of store | MEDIUM | 4063 CMP vs 4091 CUR — must filter |
| Duplicate metric keys | LOW | 9 keys |
| Quarantine / missing flags | MEDIUM | Respect Stage B flags; never impute |
| Metric name aliases across phases | LOW | Prefer `standardized_metric_name` |
| Phase 14 OID gaps | LOW for this feature | Cause-ID should bind Stage B obs, not Phase 14 peers |

**Not problems for MVP:** absence of labelled fraud causes; negative cash flows; PKR normalization.
