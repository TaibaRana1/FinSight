# Duplicate and Overlap Analysis (Phase 19)

## Policy

Original findings are **preserved**. No merges or deletions were applied.

## Pair counts by classification

| Classification | Pairs |
| --- | ---: |
| same_company_year_independent_detectors | 402 |
| same_metric_multi_detector | 177 |
| related_metric_family | 160 |
| shared_observation_ids | 158 |

## Cross-detector related pairs

Pairs with different detectors and shared/related metrics or shared observation IDs: **191**.

These indicate complementary signals that may describe the same underlying company-year event
(for example historical YoY on receivables alongside a cross-statement R2 receivables/revenue rule,
or a peer margin flag alongside historical profit change). They are **not** automatic duplicates.

## Independent co-occurrence

`same_company_year_independent_detectors` pairs share a company-year without overlapping metric
families. Treat as independent unless expert review links them.

## Limitation

Relationship classification is deterministic heuristic matching on metrics and observation IDs.
It is not a causal event model and does not prove duplicate inflation of “risk.”
