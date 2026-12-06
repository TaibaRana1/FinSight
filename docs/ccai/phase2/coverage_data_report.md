# Coverage Data Report

**Status:** COMPLETE

---

## 1. Summary counts (from live services / generation manifest)

| Metric | Value |
| --- | ---: |
| Research universe | 34 |
| Metadata catalogue | 20 |
| CCAI selectable (non-shell with usable/experimental data) | 33 |
| Observations (Stage B) | 8154 |
| Phase 13 unified findings | 313 |
| Phase 14 peer anomalies | 177 |
| Phase 17 experimental findings | 52 |
| Evidence rows (13+17+18 links) | 1067 |
| PDF allowlist paths | 122 |
| Explicit Enterprise mappings | 0 |
| LUCK quarantine rows | 18 |

---

## 2. CoverageService outputs

`CoverageService.summary()` includes:

- Research / metadata / selectable counts
- Finding counts **by corpus** with explicit non-summation note
- Per-company periods, bases, shell/experimental flags
- Exclusions from `exclusion_decisions.csv` (ADMM, PSO, LUCK note revenue)
- Quarantine count
- Limitation keys for Phase 3 disclosure UI:
  - no labelled fraud ground truth
  - no precision/recall claims
  - small peer groups
  - reporting-basis comparability
  - R5 CapEx proxy
  - severity ≠ fraud probability
  - evidence ≠ visual PDF audit
  - Phase 17 experimental only

Derived snapshot: `data/ccai/derived/corpus_index_v1.json`.

---

## 3. Exclusions & quarantines (not promoted)

| ID / subject | Outcome in CCAI layer |
| --- | --- |
| `EX_ADMM_SHELL` | `ccai_available=false` |
| `EX_PSO_CATALOGUE_ONLY` | Outside research universe; PDF denied on allowlist |
| `EX_LUCK_NOTE_REVENUE` / quarantine CSV | Observation quarantine flags retained |

---

## 4. Reporting basis & period coverage

Per-company `reporting_bases_available` derived from Stage B observations (`separate` / `consolidated` / `unconsolidated` as present). Periods from inventory/expanded usable years — not invented.
