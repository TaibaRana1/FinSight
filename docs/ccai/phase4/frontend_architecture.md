# CCAI Phase 4 — Frontend Architecture

**Status:** COMPLETE  
**Lane:** Cross-Company Anomaly Intelligence (research)  
**UI host:** Flask (`app.py`) on the same origin as `/api/ccai/*`

## Decision: Flask SPA, not Enterprise Next.js

Phases 1–3 established that CCAI APIs live on Flask port 5000. Enterprise Next.js is a separate origin (typically `:3000`). Embedding CCAI inside Enterprise would require either:

1. Cross-origin browser calls to Flask (CORS + role header complexity), or  
2. Next.js BFF proxies that duplicate Phase 3 contracts.

**Chosen approach:** serve a read-only CCAI SPA from Flask at `/ccai`, calling `/api/ccai/*` same-origin. Enterprise and Report Trust remain separate modules and only gain navigation links.

This satisfies “do not assume same origin” by *not* coupling the UI to a different origin for API traffic.

## Component map

| Asset | Role |
|---|---|
| `templates/ccai/app.html` | Shell: brand, workspace nav, sidebar, banner, role selector |
| `static/ccai/ccai.css` | Research UI styles on FinSight design tokens |
| `static/ccai/ccai-api.js` | Centralized GET client + simulated role header |
| `static/ccai/ccai-app.js` | Client router + all views |
| `app.py` `/ccai`, `/ccai/<path>` | SPA entry routes |

## Client routes

| Path | View |
|---|---|
| `/ccai` | Research dashboard |
| `/ccai/companies` | Companies explorer |
| `/ccai/companies/<ticker>` | Company detail |
| `/ccai/findings` | Findings explorer |
| `/ccai/findings/<id>?corpus=` | Finding detail |
| `/ccai/evidence/<id>` | Evidence detail |
| `/ccai/observations` | Observations explorer |
| `/ccai/compare` | Company comparison |
| `/ccai/coverage` | Research coverage |
| `/ccai/limitations` | Research disclosures |

## API base URL

`window.__CCAI__.apiBase` is injected by Jinja. Production/default value is `""` (relative same-origin). No `localhost` host is baked into the JS client.

## Cross-app navigation

| Surface | Mechanism |
|---|---|
| Mid-1 / Mid-2 | Same-origin link `/ccai` |
| CCAI → Enterprise | Optional `FINSIGHT_ENTERPRISE_ORIGIN` (empty hides link) |
| Enterprise → CCAI | Optional `NEXT_PUBLIC_CCAI_ORIGIN` → `{origin}/ccai` |

## Authentication note

Phase 3 simulated RBAC (`X-FinSight-Role` / `?role=`) is reused. The CCAI shell exposes a **Simulated role** selector and labels it as **not a verified login**. This is demonstration RBAC, not production authentication.

## Isolation guarantees

- No writes under `/api/ccai`
- No Prisma / `/api/analyze` changes
- No PDF streaming (references + page numbers only)
- Corpora labelled separately; never summed as unique anomalies
