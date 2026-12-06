# 9. Demonstration Readiness Assessment

## Required services

| Service | How to start | Port | Verified this audit |
|---|---|---|---|
| Flask (Mid + CCAI) | `python app.py` from repo root | 5000 (or `FINSIGHT_FLASK_PORT`) | LISTENING; Mid/CCAI 200 |
| Enterprise Next | `cd enterprise && npm run dev` (typical) | 3000 | LISTENING; homepage OK |
| SQLite | `DATABASE_URL` in `enterprise/.env` | file | Schema present |

## Environment variables (minimum demo)

| Variable | Needed for |
|---|---|
| *(none)* | Mid-2 gold view, CCAI with role header from SPA, Enterprise planted mode |
| `FINSIGHT_ENTERPRISE_ORIGIN` | Mid/CCAI “Open Enterprise” button |
| `NEXT_PUBLIC_CCAI_ORIGIN` | Enterprise → CCAI link |
| `SEC_USER_AGENT` | Mid-1 live SEC |
| `ANTHROPIC_API_KEY` | Optional Mid LLM / Enterprise LLM scan |
| `LEDGER_ENCRYPTION_KEY` | Persisted ledger uploads |
| `DATABASE_URL` | Prisma history |

## Clean startup procedure (recommended)

1. Ensure single Flask listener (avoid stale `:5000` — Phase 4.1 port guard).  
2. `python app.py` → open `http://127.0.0.1:5000/mid2`, `/mid1`, `/ccai`.  
3. Start Enterprise on `:3000`; set `NEXT_PUBLIC_CCAI_ORIGIN=http://127.0.0.1:5000` if cross-link desired.  
4. Optional: `set FINSIGHT_ENTERPRISE_ORIGIN=http://127.0.0.1:3000` before Flask.  
5. Smoke: Mid-2 bundle loads; CCAI dashboard shows 33/313/177/52/8154; Enterprise Run Analysis (planted).

## Assets / DB / builds

| Item | Status |
|---|---|
| Mid static JS/CSS | Present under `static/` |
| CCAI static | `static/ccai/*` |
| Mid-2 gold files | Present under `FinSight Final iteration/data/` |
| CCAI derived | `data/ccai/derived/*` including Phase 14 linkage JSON |
| Enterprise build | Dev server observed; production `next build` not re-run this audit |
| Regression | **81 passed / 0 failed** CCAI P1–P4.1 |

## Browser navigation

| Path | Expect |
|---|---|
| `/mid2` | SYS Report Trust dashboard |
| `/mid1` | AAPL-first Mid-1 console |
| `/ccai` | Research SPA |
| `:3000/` | Enterprise tabs |

## Demo readiness verdict

**READY for supervised local FYP demonstration** if the script sticks to:

- Mid-2 gold + demo-error + (optional) external audit upload  
- Mid-1 AAPL sample generate/verify/demo-error  
- Enterprise planted analysis + optional ledger CSV  
- CCAI explorers with limitations page  

**NOT READY** as a claim of production multi-tenant fraud platform.
