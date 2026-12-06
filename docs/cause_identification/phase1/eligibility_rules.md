# 2. Eligibility Rules

Implemented in `scripts/cause_identification/eligibility.py`.

## Principles

1. **Metric-level eligibility** — a company may be ELIGIBLE for revenue and INELIGIBLE for cash flow.
2. **Never reject an entire company** solely because one metric is missing.
3. **Evidence is separate from numerical comparability** — missing PDF/page does not invalidate YoY math; it sets `evidence_status`.
4. **One reporting basis per series** — never mix separate / consolidated / unconsolidated.
5. **Current-period only** — comparative (`CMP`) rows are excluded from series construction.
6. **No silent repair** — missing/quarantined/null analysis values are excluded with explicit reason codes.

## Status codes

| Status | Meaning |
|---|---|
| `ELIGIBLE` | ≥5 consecutive usable years on the metric track |
| `PARTIALLY_ELIGIBLE` | 2–4 consecutive usable years |
| `INSUFFICIENT_HISTORY` | Exactly one usable year |
| `INCOMPATIBLE_BASIS` | Requested basis not allowed / mismatch |
| `MISSING_UNIT` | Reserved (analysis path does not invent units) |
| `MISSING_EVIDENCE` | Used as reason note / evidence_status, not as sole numerical veto |
| `INELIGIBLE` | No usable series, unsupported metric, or currency failure |

## Numerical usability gates (`is_numerically_usable`)

Exclude when:

- `period_designation != current`
- missing company / basis / year / standardized metric
- `is_missing`
- quarantined
- null `analysis_value_pkr`
- missing currency or currency ≠ PKR

**Not excluded:** original `unit` label of `thousand` vs `absolute` — Stage B `analysis_value_pkr` is already absolute PKR.

## Consecutive history

Longest consecutive integer year run on the chosen observation-per-year series.

## Duplicates

If multiple usable rows share `(company, basis, metric, year)`, pick deterministically by:

1. `availability_status == available`
2. complete evidence
3. lexicographic `observation_id`

Non-selected rows are recorded as `DUPLICATE_OBSERVATION` exclusions.

## Company-level rollup

- `ELIGIBLE` if any metric is `ELIGIBLE`
- else `PARTIALLY_ELIGIBLE` if any metric is partial
- else propagate insufficient / incompatible / ineligible

## Optional companies

ATRL, FATIMA, SEARL are not evaluated in the default Phase 1 runner. They may be evaluated later via `evaluate_company_eligibility` only when explicitly requested and when metric eligibility passes.
