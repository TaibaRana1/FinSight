# Data Integrity Assessment

## What 33 / 313 / 177 / 52 / 8,154 mean — VERIFIED

| Number | Meaning | Source of truth | Live API field |
|---:|---|---|---|
| **34** | Research universe issuers (includes shell ADMM) | Registry facade / derived registry | `research_universe_count` |
| **33** | CCAI-**selectable** issuers (universe minus shell/excluded; ADMM out) | `CcaiDataAccess.ccai_selectable_companies()` | `ccai_selectable_count` / companies `count` |
| **20** | Metadata catalogue overlap size | metadata companies CSV | `metadata_catalogue_count` |
| **313** | Phase 13 unified multi-detector finding rows | Frozen Phase 13 CSV via findings service | `finding_counts_by_corpus.phase13_unified` |
| **177** | Phase 14 expanded peer anomaly rows | Frozen Phase 14 corpus | `phase14_peer` |
| **52** | Phase 17 experimental overlay rows | Frozen Phase 17 corpus | `phase17_experimental` |
| **8,154** | Phase 15 Stage B corrected observation rows | Observations store | `observation_count` |
| **18** | Quarantine records (not promoted) | Coverage service | `quarantine_count` |

**Audit probe (2026-12-06):** coverage `discrepancies: {}` vs `reference_expectations` — live equals reference for all keys above.

**Important:** 313 + 177 + 52 must **not** be treated as unique anomalies. UI copy states this on dashboard; API meta includes `corpus_note` on findings list.

## Frontend totals vs backend — VERIFIED

Dashboard KPIs bind directly to coverage response fields (`renderDashboard`). No client-side arithmetic of corpus totals into a “unique” KPI.

Companies explorer footer: “33 companies shown …” derived from filtered row length after API selectable set (ADMM/PSO absent — probe `False`).

## IDs and relationships — VERIFIED

| Check | Result | Evidence |
|---|---|---|
| Finding tickers ⊆ selectable set | **0 orphans** | Service probe `FINDING_TICKERS_NOT_SELECTABLE []` |
| Ambiguous finding IDs across corpora | **0** | `AMBIGUOUS_FINDING_IDS 0` (API path still handles 409) |
| ADMM selectable | **No** | `GET /companies/ADMM` → 404; tests |
| PSO promoted | **No** | Phase 1/2/3 tests + companies list |
| Finding → evidence → observation | Present when evidence exists | Sample Phase 13 detail: 2 evidence, 2 observations |
| Duplicate finding_id across corpora | None currently | Probe |

## Experimental consistency — VERIFIED

- All 52 Phase 17 findings `experimental=True`  
- Non-17 experimental count = 0  

## Observation missing policy — VERIFIED with caveat

- UI never coerces null → 0 (`fmt` / `fmtNum`).  
- Caveat **M2**: some rows have null `analysis_value_pkr` with `is_missing=false` (often comparative / non-analysis columns). Display still says “missing” for the numeric cell — honest, but under-explained.

## Frozen research files — VERIFIED

Phase 1 hash tests still pass (`TestFrozenArtefactImmutability`, Phase 2/3 frozen hash tests). Audit did not regenerate findings or rewrite Phase 13–19 outputs.
