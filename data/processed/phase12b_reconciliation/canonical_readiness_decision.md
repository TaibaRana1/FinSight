# Canonical Readiness Decision (Phase 12B Freeze for Phase 13)

Generated (UTC): `2026-12-06T15:02:42Z`

## Decision summary

Phase 13 must consume **one canonical readiness table**:

**`data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`**

Both original audit directories remain preserved historical artifacts and must not be overwritten:

- `data/processed/expanded_readiness/` (Audit A)
- `data/processed/phase12b/` (Audit B)

Neither report is adopted wholesale. The freeze is an explicit hybrid after reconciling every difference.

## Why neither raw report is silently preferred

| Report | Overall | Issue if used alone |
| --- | --- | --- |
| Audit A | 20 Ready / 11 Partial / 3 Not Ready | Promotes peer-Excluded KAPCO/SEARL to Overall Ready |
| Audit B | 17 Ready / 14 Partial / 3 Not Ready | Uses superseded `CROSS_PAIRS` catalog that under-counts NRL |

Canonical hybrid:

1. **Capability classes** from Audit A (including Audit A `CROSS_PAIRS`)
2. **Overall aggregation** with Audit B’s stricter Excluded-first ordering

Canonical overall counts: **Ready=18, Partially Ready=13, Not Ready=3**.

Company-level effects vs Audit A: KAPCO and SEARL demoted Ready→Partially Ready. NRL remains Ready.

## Authoritative overall readiness classifications

Use `overall_readiness` in `canonical_capability_readiness.csv`.

Rule:

1. No usable absolute-PKR years → `Not Ready`
2. If `peer_relative_readiness=Excluded` and cross-statement is Ready/Partial → `Partially Ready`
3. Else if ≥3 of {peer, cross, historical, evidence} are `Ready` → `Ready`
4. Else if ≥1 `Ready` or ≥2 `Partially Ready` → `Partially Ready`
5. Else `Not Ready`

## Historical detection minimum years

- **Ready:** ≥ **3** consecutive usable absolute-PKR years
- **Partially Ready:** exactly **2** consecutive usable years
- **Not Ready:** ≤ 1
- **Participate in historical detection:** Ready or Partially Ready (i.e., ≥2 consecutive years)
- Do not interpolate missing years

## Peer-relative participation rules

- Same industry, same financial year, same reporting basis
- ≥3 eligible companies including the target
- ≥3 common usable indicators
- Never mix consolidated with separate/unconsolidated
- Never cross industries
- **Participate:** peer-relative readiness Ready or Partially Ready
- Industries with &lt;3 companies remain peer-Excluded even if other capabilities are strong

## Cross-statement participation rules

- Required metric pairs must exist as usable current-period absolute-PKR values in the **same year and same reporting basis**
- Non-applicable industry indicators are skipped (not treated as missing)
- **Canonical pair catalog** (Audit A — Phase 13 freeze):

  - `profit_after_tax` vs `operating_cash_flow` (`pat_vs_ocf`)
  - `revenue` vs `gross_profit` (`revenue_vs_gross_profit`)
  - `revenue` vs `operating_profit` (`revenue_vs_operating_profit`)
  - `total_assets` vs `total_liabilities` (`assets_vs_liabilities`)
  - `total_liabilities` vs `equity` (`liabilities_vs_equity`)
  - `current_assets` vs `current_liabilities` (`ca_vs_cl`)
  - `long_term_borrowings` vs `finance_cost` (`borrowings_vs_finance_cost`)
  - `short_term_borrowings` vs `finance_cost` (`st_borrowings_vs_finance_cost`)

- **Ready:** ≥6 testable pair instances; **Partial:** ≥1; **Not Ready:** 0
- **Participate:** Ready or Partially Ready
- Do **not** use Audit B’s alternate 6-pair catalog for Phase 13

## Evidence participation rules

- Current-period rows must carry provenance fields (PDF path, page, original label, metric, value, year, basis, unit, currency, availability, validation)
- **Ready:** ≥95% of current rows fully traceable and ≥10 traceable rows
- **Partial:** ≥70%
- **Participate:** Ready or Partially Ready
- Evidence Ready does **not** require usable absolute-PKR analytic status (ILP/LUCK can be Evidence Ready while Peer/Overall Not Ready)
- Only **ADMM** is Evidence Not Ready in the current expanded dataset

## Exact canonical file Phase 13 must consume

```text
data/processed/phase12b_reconciliation/canonical_capability_readiness.csv
```

Supporting reconciliation artifacts (not alternate readiness authorities):

- `readiness_classification_comparison.csv`
- `capability_flag_comparison.csv`
- `threshold_comparison.md`
- `reconciliation_validation.csv`
- `canonical_readiness_decision.md` (this file)

Coverage matrices may still be read from `data/processed/expanded_readiness/` for documentation, but **detection-engine participation gates must come only from the canonical CSV**.

## Canonical participation flag confirmation

| Capability | Canonical participate count | Matches both prior audits? |
| --- | ---: | --- |
| Peer-relative | 23 | yes |
| Cross-statement | 31 | yes |
| Historical | 25 | yes |
| Evidence | 33 | yes |

All 34 company-level canonical participation flags match both Audit A and Audit B (`canonical_matches_both_audits=yes`).

## Validation

See `reconciliation_validation.csv`. All checks must pass before Phase 13.
