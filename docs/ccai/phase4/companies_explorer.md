# CCAI Phase 4 — Companies Explorer

**Routes:** `/ccai/companies`, `/ccai/companies/<ticker>`  
**APIs:** `GET /api/ccai/companies`, `GET /api/ccai/companies/<ticker>`

## List view

Searchable / filterable table columns:

- Company name (`display_name`)
- Ticker
- Industry
- Available reporting years
- Reporting bases
- Finding availability
- Research status (phase17 flag when present)

Filters mapped to API query params where supported (`industry`, `year`, `basis`, `finding_availability`) plus client-side name/ticker search (`q`).

## Detail view

Shows overview, industry/peer sector, years/bases, findings-by-corpus bars, observation coverage, evidence row counts, related findings table, and research disclaimer / banner.

## Exclusions

- **ADMM** is not CCAI-selectable (API returns 404 `NOT_CCAI_AVAILABLE`) — UI surfaces the API error.
- **PSO** catalogue-only and Enterprise tenants are not auto-added to the selectable registry.

No write controls are presented.
