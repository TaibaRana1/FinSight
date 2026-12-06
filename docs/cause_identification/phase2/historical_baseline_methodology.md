# 2. Historical Baseline Methodology

## Source

Frozen Phase 1 `financial_change_results.json` only. No Stage B re-extraction, no interpolation, no fabricated years.

## Series key

`(company_id, reporting_basis, canonical_metric)` using the eight approved Tier A tracks.

## Prior window

For a change ending in financial year \(T\), the baseline sample is all earlier Phase 1 change records in the same series with `financial_year < T` and evaluable `calculation_status` ∈ {`OK`, `OK_NEGATIVE_PRIOR`, `ABSOLUTE_ONLY_ZERO_PRIOR`}.

## Features

| Feature | When used |
|---|---|
| `pct_change` | Primary when Phase 1 `calculation_status=OK` and percentage present |
| `abs_change` | Fallback for negative-prior / zero-prior / thin pct history |

Negative-prior percentages are **excluded** from the `pct_change` historical sample so they are not treated as ordinary positive-base percentages.

## Baseline statistics

For the chosen feature sample:

- median
- MAD (raw)
- MAD_eff (materiality floor applied — see statistical methodology)

## Insufficient history

If fewer than 2 prior feature observations exist → `INSUFFICIENT_HISTORY` (not NORMAL, not ANOMALOUS).
