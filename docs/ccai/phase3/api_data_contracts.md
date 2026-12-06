# CCAI API Data Contracts

**Status:** COMPLETE

---

## Envelope

```json
{
  "success": true,
  "data": {},
  "meta": { "page": 1, "page_size": 20, "total": 100, "auth": {} }
}
```

```json
{
  "success": false,
  "error": { "code": "NOT_FOUND", "message": "...", "details": {} }
}
```

---

## Finding object (list/detail)

| Field | Type | Notes |
| --- | --- | --- |
| `finding_id` | string | Original research ID |
| `corpus` | string | `phase13_unified` / `phase14_peer` / `phase17_experimental` |
| `ticker` | string | PSX ticker |
| `reporting_year` | int\|null | |
| `reporting_basis` | string\|null | |
| `finding_type` | string | |
| `severity` | string\|null | Not fraud probability |
| `explanation` | string\|null | |
| `evidence_available` | bool | |
| `observation_available` | bool | |
| `experimental` | bool | True for Phase 17 |
| `provenance` | object | Source file + notes |
| `disclaimer` | string | Investigative signal only |

---

## Observation object

Numeric fields (`observed_value_numeric`, `analysis_value_pkr`) may be **null**. Clients must not treat null as 0.

---

## Evidence object

| Field | Notes |
| --- | --- |
| `source_pdf_reference` | Repo-relative path only |
| `pdf_page` | null if unavailable (never invented) |
| `pdf_access` | `allowlisted` \| `not_allowlisted` |
| `missing_fields` | Explicit gaps |

---

## Coverage object

Includes live counts, `finding_counts_by_corpus` (separate), `reference_expectations`, and `discrepancies` when live ≠ expected.

---

## Research limitations

List endpoints embed `research_limitations` metadata so Phase 4 UI can disclose Phase 1 limitations without hardcoding detection claims.
