# CCAI API Endpoint Reference

Base URL: `http://127.0.0.1:5000/api/ccai`  
Auth: claimed role via `X-FinSight-Role` header or `?role=` (`admin|analyst|auditor`)

---

## GET `/health`

Service + source availability. Returns HTTP 200 when `status=ok`, else 503 when degraded.

---

## GET `/companies`

Lists **CCAI-selectable** companies (expected 33).

| Query | Description |
| --- | --- |
| `industry` | Exact industry match (case-insensitive) |
| `year` / `reporting_period` | Must appear in available years |
| `basis` / `reporting_basis` | Must appear in available bases |
| `finding_availability` | `true`/`false` |

---

## GET `/companies/<ticker>`

Company detail including finding counts by corpus, observation/evidence coverage, limitations.  
404 for unknown, shell (ADMM), or catalogue-only (PSO) tickers.

---

## GET `/findings`

| Query | Notes |
| --- | --- |
| `ticker`, `industry`, `year`, `basis` | Filters |
| `corpus` | `phase13_unified` \| `phase14_peer` \| `phase17_experimental` |
| `finding_type`, `severity`, `experimental` | Filters |
| `page`, `page_size` | Pagination (`page_size` ≤ 100) |
| `sort_by` | `finding_id\|ticker\|year\|severity\|corpus\|finding_type` |
| `sort_order` | `asc\|desc` |

Each row is corpus-tagged. Do not sum corpora as unique anomalies.

---

## GET `/findings/<finding_id>`

Optional `?corpus=`. If the ID exists in multiple corpora without `corpus`, returns **409** `AMBIGUOUS_FINDING_ID`.

Includes associated evidence, observations, limitations, disclaimer.

---

## GET `/evidence/<evidence_id>`

Evidence detail with repo-relative PDF reference (allowlisted). Missing evidence → 404. Does not invent page numbers.

---

## GET `/observations`

| Query | Notes |
| --- | --- |
| `ticker`, `metric`, `year`, `basis` | Filters |
| `page`, `page_size`, `sort_by`, `sort_order` | Pagination/sort |

Source: Phase 15 Stage B corrected observations. Null values remain null.

---

## GET `/coverage`

Live coverage summary, exclusions, quarantines, finding counts by corpus, reference expectation discrepancies (empty when counts match).

---

## Example

```http
GET /api/ccai/findings?corpus=phase13_unified&ticker=KOHC&page_size=5
X-FinSight-Role: analyst
```
