# Integration Assessment

## Report Trust (Mid-1 / Mid-2) — VERIFIED unaffected

| Check | Result | Evidence |
|---|---|---|
| `GET /mid1` | 200 | `app.test_client` / live urllib |
| `GET /mid2` | 200 | Live urllib; HTML contains “Cross-Company Intelligence” |
| Mid API routes registered | Present | Flask url_map includes `/api/mid1/*`, `/api/mid2/*` |
| CCAI nav added | Present | `templates/mid1.html`, `templates/mid2.html` links to `/ccai` |
| Mid functionality overwritten? | No | Only nav link insertions; Mid pipelines untouched in audit |

**Issue M1:** Enterprise button still `http://localhost:3000/` in Mid templates.

## Fraud & Transaction Intelligence (Enterprise) — VERIFIED present

| Check | Result | Evidence |
|---|---|---|
| Dev server `:3000` | Listening, HTTP 200 | `netstat` PID 7808; urllib homepage |
| `POST /api/analyze` route file | Exists (5189 bytes) | `enterprise/src/app/api/analyze/route.ts` |
| Enterprise CCAI API tree | Absent (correct) | No `enterprise/src/app/api/ccai` (Phase 3/4 tests) |
| Header CCAI link | Env-gated | `NEXT_PUBLIC_CCAI_ORIGIN` in `header.tsx` + `.env.example` |

Enterprise was not fully re-run as an analysis job in this audit (would require ledger/demo interaction). Route presence + homepage smoke + isolation tests support “unaffected” for Phase 4 scope.

## Flask routes & assets — VERIFIED

```
/ccai, /ccai/, /ccai/<path:subpath>
/api/ccai/{companies,companies/<ticker>,findings,findings/<id>,
           evidence/<id>,observations,coverage,health}
static/ccai/ccai.css|ccai-api.js|ccai-app.js
templates/ccai/app.html
```

Same-origin: `api_base=""` in `app._ccai_page()` — no hardcoded `localhost:5000` in CCAI JS (Phase 4 test).

Env vars:

| Variable | Purpose |
|---|---|
| `FINSIGHT_ENTERPRISE_ORIGIN` | Optional CCAI → Enterprise link |
| `NEXT_PUBLIC_CCAI_ORIGIN` | Optional Enterprise → CCAI link |

## Port / process state (audit snapshot)

| Port | Status |
|---|---|
| `127.0.0.1:5000` | Single LISTENING (Flask) |
| `0.0.0.0:3000` | Enterprise Next listening |
| Historical risk | Multiple Flask PIDs can serve stale apps (**M5**) |

## Overwrite check — VERIFIED

- No Prisma CCAI models (`enterprise/prisma/ccai` absent).  
- No Phase 13–19 regeneration.  
- CCAI blueprint remains GET-only.  
- Report Trust and Enterprise remain separate origins/modules.
