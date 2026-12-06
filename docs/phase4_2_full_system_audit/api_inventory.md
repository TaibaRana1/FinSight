# 5. API Inventory

Verified via `app.url_map` + Enterprise `src/app/api/**` (audit date).

## Flask (`app.py` :5000)

### Pages

| Method | Path |
|---|---|
| GET | `/` → redirect `/mid2` |
| GET | `/mid1`, `/mid2` |
| GET | `/ccai`, `/ccai/`, `/ccai/<path>` |

### Mid-1

| Method | Path |
|---|---|
| GET | `/api/mid1/companies` |
| GET | `/api/mid1/companies/<ticker>/data` |
| POST | `/api/mid1/companies/<ticker>/generate` |
| POST | `/api/mid1/companies/<ticker>/verify` |
| POST | `/api/mid1/companies/<ticker>/demo-error` |

### Mid-2

| Method | Path |
|---|---|
| GET | `/api/mid2/status` |
| GET | `/api/mid2/bundle` |
| GET | `/api/mid2/samples` |
| POST | `/api/mid2/audit` |
| POST | `/api/mid2/demo-error` |

### CCAI (GET only)

| Method | Path |
|---|---|
| GET | `/api/ccai/health` |
| GET | `/api/ccai/companies` |
| GET | `/api/ccai/companies/<ticker>` |
| GET | `/api/ccai/findings` |
| GET | `/api/ccai/findings/<finding_id>` |
| GET | `/api/ccai/evidence/<evidence_id>` |
| GET | `/api/ccai/observations` |
| GET | `/api/ccai/coverage` |

Auth: `X-FinSight-Role` or `?role=` required (`scripts/ccai/api/auth.py`).

## Enterprise Next (`:3000`)

| Method | Path | File |
|---|---|---|
| POST | `/api/analyze` | `enterprise/src/app/api/analyze/route.ts` |
| GET | `/api/analysis-history` | `.../analysis-history/route.ts` |
| POST | `/api/llm-context` | `.../llm-context/route.ts` |
| GET/POST | `/api/audit` | `.../audit/route.ts` |
| POST | `/api/ledger/companies` | `.../ledger/companies/route.ts` |
| GET/POST | `/api/ledger/uploads` | `.../ledger/uploads/route.ts` |
| GET/DELETE | `/api/ledger/uploads/[uploadId]` | `.../ledger/uploads/[uploadId]/route.ts` |
| GET | `/api` | Hello-world placeholder |

**Absent:** `enterprise/src/app/api/ccai` (intentional).

## Health / smoke (executed this audit)

| Check | Result |
|---|---|
| `/mid1`, `/mid2`, `/ccai` | 200 |
| `/api/mid2/status` | 200 |
| CCAI suite | 81 passed |
| Ports | `:5000` Flask, `:3000` Next listening |
