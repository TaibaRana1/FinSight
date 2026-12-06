# CCAI Phase 4 — Dashboard Implementation

**Route:** `/ccai`  
**Primary APIs:** `GET /api/ccai/coverage`, `GET /api/ccai/health`, `GET /api/ccai/companies`, `GET /api/ccai/findings`

## KPI cards (live API values)

| Card | Source field |
|---|---|
| CCAI-selectable companies | `ccai_selectable_count` (+ universe count hint) |
| Phase 13 findings | `finding_counts_by_corpus.phase13_unified` |
| Phase 14 peer findings | `finding_counts_by_corpus.phase14_peer` |
| Phase 17 experimental | `finding_counts_by_corpus.phase17_experimental` |
| Observations | `observation_count` |
| Quarantined records | `quarantine_count` |
| API health | `/api/ccai/health` status |

Reference expectations (33 / 313 / 177 / 52 / 8154) are **not** hardcoded into the UI. They may appear in API `reference_expectations` for validation only.

## Sections

1. **Research overview** — KPI strip from coverage + health  
2. **Finding distribution by corpus** — bar chart from live corpus counts (separate series)  
3. **Industry coverage** — bar chart derived from `/api/ccai/companies` industries  
4. **Notable findings** — sample Phase 13 rows (newest years)  
5. **Experimental indicators** — short callouts + link to limitations  
6. **Banner** — global research notice (not fraud proof)

Company and reporting-period coverage detail is deepened on `/ccai/coverage`.

## Empty / error / loading

- Loading: `ccai-loading` placeholder while coverage/health fetch  
- Error: status banner + empty panel with API error code/message  
- No mock substitution when APIs fail
