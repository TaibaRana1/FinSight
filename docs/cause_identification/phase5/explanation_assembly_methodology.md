# 2. Explanation Assembly Methodology

## Priority gate

Only Phase 2 classifications **ANOMALOUS** and **WATCH** receive explanations (72 records).  
**NORMAL** and **INSUFFICIENT_HISTORY** are recorded in `explanation_exclusions.csv` and are never promoted.

## Join keys

Each explanation is keyed by:

`(company_id, reporting_basis, financial_year, metric)`

Unrelated anomalies in the same company-year are **not** merged.

## Evidence attachment

1. **Phase 1** — matching YoY change; Stage B observation IDs from change or `phase1_source`.
2. **Phase 3** — contribution analysis for the same target metric; component rows when present.
3. **Phase 4** — relationship evaluations for the same company/basis/year where the anomaly metric is `target_metric` or `related_metric`.

## Narrative construction

Narratives are concatenations of deterministic claim sentences (C01 movement, C02 contribution stance, up to two association claims, classification meta, limitations). No free-form generative model is used.

## Safeguards applied during assembly

- Invalid / negative-prior percentages withheld
- Partial bridges labeled incomplete
- Associations labeled non-causal
- Conflicts retained, not dropped
- Approved reporting basis enforced per Tier A track
