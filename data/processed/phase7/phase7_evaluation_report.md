# Phase 7 Evaluation Report

Generated (UTC): `2026-12-06T13:37:11Z`

## Experimental scope (real companies)

- Companies evaluated: **14** (`ANL, BWCL, CHCC, FCCL, FML, GATM, KML, KOHC, KTML, NCL, NML, PIOC, POWER, SFL`)
- Comparable peer groups (n≥4): **104**
- Firm-year-metric observations scored: **472**
- Anomalies flagged (`is_anomaly=yes`): **144**

### Anomalies by method flag (a row may contribute to multiple methods)

- iqr: 99
- modified_z_score: 114
- z_score: 93

### Method agreement among anomalies

- methods_agreeing=1: 51
- methods_agreeing=2: 24
- methods_agreeing=3: 69

## Peer-group size sensitivity

| min_n | groups | scored | anomalies | companies |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 116 | 508 | 158 | 17 |
| 4 | 104 | 472 | 144 | 14 |
| 5 | 54 | 272 | 76 | 14 |

## Exclusions

- Total excluded ratio rows / membership attempts: **592**

- ratio_calculation_status=unavailable: 362
- peer_group_size_2_below_minimum_4: 144
- peer_group_size_1_below_minimum_4: 50
- peer_group_size_3_below_minimum_4: 36

## Synthetic test performance (separate partition)

- Tests: 8
- Pass: 8
- Fail: 0

Synthetic tests verify detector mechanics on controlled numeric panels. They are **not** estimates of precision/recall on real PSX observations (no independently reviewed ground-truth anomaly labels).

## False-positive / missing-data risks

- Small peer panels (especially n=4) increase chance of geometric outliers; primary run flagged 144/472 scored cells (30.5%) — treat single-method flags cautiously.
- Multi-method agreement subset (methods≥2): 93 anomalies.
- Heterogeneous business models within cement/textile still remain after sector filters.
- Debt-to-equity construction can use borrowings sum or total-liabilities fallback (Phase 6 method) — peer comparisons remain basis-matched but definition risk remains.
- Missing ratios shrink panels; affected firm-years are omitted, not imputed.
- Unit-unknown Phase 6 observations never enter ratio panels.

## Visualizations

- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\boxplot_gross_profit_margin.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\boxplot_net_profit_margin.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\anomaly_heatmap.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\method_agreement.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\company_vs_peers_ANL_2021_separate_current_ratio.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\company_vs_peers_ANL_2021_separate_net_profit_margin.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\company_vs_peers_ANL_2021_separate_operating_cash_flow_to_net_profit.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\company_vs_peers_ANL_2021_separate_quick_ratio.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\company_vs_peers_ANL_2022_separate_current_ratio.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\company_vs_peers_ANL_2022_separate_quick_ratio.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\historical_trend_net_profit_margin_separate.png`
- `C:\Users\hp\Music\FinSight-Fraud-Detection-System\FinSight\data\processed\phase7\figures\synthetic_test_outcomes.png`

## Known methodological limitations

1. Statistical unusualness ≠ fraud or accounting irregularity.
2. No cross-statement consistency checks yet (deferred).
3. Leave-one-out on small n remains noisy.
4. Consolidated vs separate panels are separate experiments; coverage differs by issuer labeling.
5. Temporal context is descriptive only in Phase 7.
6. ANL FY2023–FY2025 remain absent from inputs due to Phase 5 extraction gaps.

## Recommendation for Phase 8

**Yes — results justify proceeding to Phase 8** for explanation packaging / trustworthy reporting workflows, provided Phase 8 continues to treat outputs as peer-relative signals with provenance — not fraud labels. Evidence: 14 companies scored across 104 comparable groups; synthetic detector checks 8/8 passed; 144 real peer-relative flags available for qualitative review.
