# CCAI Phase 4 — Findings Explorer

**Routes:** `/ccai/findings`, `/ccai/findings/<finding_id>`  
**APIs:** `GET /api/ccai/findings`, `GET /api/ccai/findings/<finding_id>`

## List view

Columns: finding ID, company/ticker, year, basis, type, corpus pill, evidence availability, experimental/severity flags.

Filters (serialized to API):

- ticker, industry, year, basis  
- corpus (`phase13_unified` / `phase14_peer` / `phase17_experimental`)  
- finding_type, severity, experimental  
- sort_by / sort_order  
- page / page_size

Pagination controls use API `meta.page`, `meta.total_pages`, `meta.total`.

## Corpus labelling

| Corpus key | UI label |
|---|---|
| `phase13_unified` | Phase 13 — Multi-Detector |
| `phase14_peer` | Phase 14 — Peer Anomaly |
| `phase17_experimental` | Phase 17 — Experimental |

UI copy states corpora must not be treated as a unique anomaly total. Experimental rows use a distinct pill.

## Detail view

Explanation, company/year/basis, type, detector/source, severity, corpus, experimental flag, evidence table (links to `/ccai/evidence/<id>`), related observations, provenance JSON, disclaimer.

### Ambiguous IDs

If the API returns `409 AMBIGUOUS_FINDING_ID`, the UI lists corpora and requires an explicit `?corpus=` choice. No invented disambiguation.
