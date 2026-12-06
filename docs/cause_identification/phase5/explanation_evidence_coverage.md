# 8. Explanation Evidence Coverage

| Artifact | Rows |
|---|---:|
| Explanations | 72 |
| Evidence rows | 457 |
| Claims | 358 |
| Claims with evidence references | 358 |
| Contribution rows linked | 20 |
| Relationship rows linked | 77 |
| Exclusions (NORMAL / INSUFFICIENT_HISTORY / etc.) | 370 |
| Conflicts | 45 |

## Coverage notes

- Every priority anomaly has a Phase 2 evidence row and (when available) Phase 1 + Stage B observation IDs  
- Phase 3 analyses exist for all 72 priority anomalies (by design of Phase 3)  
- Phase 4 links only when a registered relationship involves the anomaly metric in that company-year (77 links across the set)  
- Cross-company evidence contamination checks: **PASS**  
