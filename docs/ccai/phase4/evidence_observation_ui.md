# CCAI Phase 4 — Evidence & Observation UI

## Evidence

**Route:** `/ccai/evidence/<evidence_id>`  
**API:** `GET /api/ccai/evidence/<evidence_id>`

Displays:

- Description  
- Associated finding ID (link back)  
- Company, year, basis  
- Financial metric / value / unit  
- Source PDF reference + page number  
- PDF access status (`allowlisted` / `not_allowlisted`)  
- Observation reference  
- Disclaimer: evidence checks ≠ visual PDF audit  

**Not implemented (by design):** PDF streaming / arbitrary file open. Phase 1 allowlist remains backend-only until a future approved viewer.

## Observations

**Route:** `/ccai/observations`  
**API:** `GET /api/ccai/observations`

Table columns: observation ID, company/ticker, metric, `analysis_value_pkr`, unit, year, basis, quarantine/missing flags.

Filters: ticker, metric, year, basis + pagination.

### Missing-value policy

- `null` / absent numeric values render as **missing**, never `0`.  
- No frontend recalculation of financial metrics.  
- Quarantine flags shown distinctly from missing.
