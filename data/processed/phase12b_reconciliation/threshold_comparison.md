# Phase 12B Threshold Comparison

Generated (UTC): `2026-12-06T15:02:42Z`

## Sources compared

| Label | Directory | Key CSV | Markdown report |
| --- | --- | --- | --- |
| Audit A (expanded readiness) | `data/processed/expanded_readiness/` | `anomaly_detection_readiness.csv`, `company_readiness_summary.csv` | `expanded_dataset_readiness_report.md` |
| Audit B (capability readiness) | `data/processed/phase12b/` | `capability_readiness_by_company.csv` | `phase12b_capability_readiness_report.md` |

Neither directory was modified by this reconciliation.

## Headline totals

| Metric | Audit A (`expanded_readiness`) | Audit B (`phase12b`) | Match? |
| --- | ---: | ---: | --- |
| Overall Ready | 20 | 17 | NO |
| Overall Partially Ready | 11 | 14 | NO |
| Overall Not Ready | 3 | 3 | yes |
| Peer-relative participate | 23 | 23 | yes |
| Cross-statement participate | 31 | 31 | yes |
| Historical participate | 25 | 25 | yes |
| Evidence participate | 33 | 33 | yes |

## Discrepancy inventory (all differences)

Exactly **3** companies differ on overall readiness: **KAPCO, NRL, SEARL**.

| Company | Root cause | Audit A overall | Audit B overall | Canonical overall |
| --- | --- | --- | --- | --- |
| KAPCO | Overall rule order (peer Excluded) | Ready | Partially Ready | Partially Ready |
| SEARL | Overall rule order (peer Excluded) | Ready | Partially Ready | Partially Ready |
| NRL | Different `CROSS_PAIRS` catalogs → cross Ready vs Partial → overall cascade | Ready | Partially Ready | Ready |

No differences in peer / historical / evidence classes for any company.
No differences in consecutive usable-year counts for any company.
No differences in participation flags (peer 23, cross 31, historical 25, evidence 33).
Input observation universe is the same expanded dataset; differences are **rule/catalog**, not divergent extracts.

## 1. Overall readiness difference (20/11/3 vs 17/14/3)

Two independent mechanisms produce the 3-company gap.

### 1a. Overall aggregation rule order — KAPCO, SEARL

Capability classes are identical for these companies:

- `peer=Excluded`, `cross=Ready`, `historical=Ready`, `evidence=Ready`

**Audit A rule order** (`audit_expanded_dataset_readiness.py`):

1. No usable years → Not Ready
2. **If count(Ready among peer,cross,hist,evid) ≥ 3 → Overall Ready**
3. Else if peer is Excluded and cross is Ready/Partial → Partially Ready
4. Else if ≥1 Ready or ≥2 Partial → Partially Ready

Effect: Excluded does not count as Ready, but the other three Ready classes still yield Overall Ready.

**Audit B rule order** (`run_phase12b_capability_readiness.py`):

1. No usable years → Not Ready
2. **If peer is Excluded and cross is Ready/Partial → Overall Partially Ready** (applied first)
3. Else if count(Ready) ≥ 3 → Overall Ready
4. Else if ≥1 Ready or ≥2 Partial → Partially Ready

Effect: KAPCO and SEARL remain Overall Partially Ready.

### 1b. Cross-statement pair catalog — NRL

Thresholds are identical (`pairs ≥ 6 → Ready`, `≥ 1 → Partial`). Pair **counts** differ because the pair catalogs differ.

| Audit | NRL testable pairs | Cross class | Overall |
| --- | ---: | --- | --- |
| A | 6 | Ready | Ready (peer Partial + 3 Ready) |
| B | 5 | Partially Ready | Partially Ready (only 2 Ready) |

**Audit A `CROSS_PAIRS` (8 pairs — canonical freeze):**

  - `profit_after_tax` vs `operating_cash_flow` (`pat_vs_ocf`)
  - `revenue` vs `gross_profit` (`revenue_vs_gross_profit`)
  - `revenue` vs `operating_profit` (`revenue_vs_operating_profit`)
  - `total_assets` vs `total_liabilities` (`assets_vs_liabilities`)
  - `total_liabilities` vs `equity` (`liabilities_vs_equity`)
  - `current_assets` vs `current_liabilities` (`ca_vs_cl`)
  - `long_term_borrowings` vs `finance_cost` (`borrowings_vs_finance_cost`)
  - `short_term_borrowings` vs `finance_cost` (`st_borrowings_vs_finance_cost`)

**Audit B `CROSS_PAIRS` (6 pairs — superseded for Phase 13):**

  - `profit_after_tax` vs `operating_cash_flow` (`pat_vs_ocf`)
  - `revenue` vs `gross_profit` (`revenue_vs_gross_profit`)
  - `total_assets` vs `operating_cash_flow` (`assets_vs_ocf`)
  - `total_liabilities` vs `equity` (`liabilities_vs_equity`)
  - `revenue` vs `trade_receivables` (`revenue_vs_receivables`)
  - `inventory` vs `cost_of_sales` (`inventory_vs_cos`)

NRL Audit A examples include `2021|separate|assets_vs_liabilities` (present only in Audit A catalog). Audit B examples lack that pair and use a different set (`assets_vs_ocf`, `revenue_vs_receivables`, `inventory_vs_cos`, etc.).

## 2. Historical detection thresholds

**Both audits use the same thresholds:**

| Classification | Rule (both scripts) |
| --- | --- |
| Historical Ready | consecutive usable years **≥ 3** |
| Historical Partially Ready | consecutive usable years **= 2** |
| Historical Not Ready | consecutive usable years **≤ 1** or none |

Historical class counts match. Consecutive year values match company-by-company.

**Why reports looked like “≥2 vs ≥3”:**  
`participate_historical=yes` includes Ready **and** Partially Ready → **25** participants. That is participation, not a Ready threshold of 2 years. Ready still requires ≥3 consecutive years.

## 3. Evidence capability = 33 and “only ADMM blocked”

Consistent across both audits:

- Evidence participate = 33
- Evidence Not Ready = **ADMM only**
- **ILP and LUCK are Evidence Ready** despite Peer/Overall Not Ready (`unit_unknown`): provenance completeness can pass without usable absolute-PKR analytic values.

## 4. Peer-relative participate = 23

Consistent: expanded=23, phase12b=23, canonical=23.

## 5. Cross-statement participate = 31

Consistent: expanded=31, phase12b=31, canonical=31.

NRL participates under both audits (`yes`) even though its Ready/Partial class differs — participation includes Partial.

## 6. Input dataset

Both audits score the same expanded observation universe. Differences are classification aggregation / pair-catalog rules, not divergent observation extracts.

## Source file hashes (read-only confirmation)

- `data/processed/expanded_readiness/anomaly_detection_readiness.csv`: `f8d962cdbdc20f722e42b15cf47419097137d54b5950f5b34ddae07f666784ba`
- `data/processed/expanded_readiness/company_readiness_summary.csv`: `353cc16ffc602790bd4dea80fcb88a1cc5e16cd691adfbc48f69394d6b07dc59`
- `data/processed/expanded_readiness/expanded_dataset_readiness_report.md`: `386f73a2a333057ba34e9d17bd6a49aebca34e21d3cc26f80a2d3473281a3063`
- `data/processed/phase12b/capability_readiness_by_company.csv`: `ff92e8a5497e9e75220e047c886ed00a655d099768a856e932ca3ecc86adcc00`
- `data/processed/phase12b/phase12b_capability_readiness_report.md`: `2874c9498f11940bf3b2596b19befcf82f78ae3de1a6664dafe0340a4234bb4f`
