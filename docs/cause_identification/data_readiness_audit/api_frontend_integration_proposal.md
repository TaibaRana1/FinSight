# 12. API and Frontend Integration Proposal

## Backend (Flask)

Host beside existing CCAI routes (`scripts/ccai/` / Mid Flask app on `:5000`). Suggested read-only surface:

| Endpoint | Purpose |
|---|---|
| `GET /api/causes/health` | Engine version + dataset fingerprint |
| `GET /api/causes/eligibility?ticker=&basis=` | Family bands + metric-level flags |
| `GET /api/causes/series?ticker=&basis=&metrics=` | Comparable annual series |
| `GET /api/causes/changes?ticker=&basis=&from=&to=` | ChangeDetection outputs |
| `GET /api/causes/contributions?ticker=&basis=&year=&target=` | ContributionAnalysis |
| `GET /api/causes/investigate?ticker=&basis=&year=` | Cross-statement signals |
| `GET /api/causes/explanation?…` | Assembled ExplanationEngine payload |

Auth: reuse simulated RBAC (`X-FinSight-Role`) patterns from CCAI.

**Dependencies:** `ObservationsService`, company registry, PDF allowlist helpers, Phase 4.1 value semantics.  
**Forbidden:** mutating Stage B CSV; writing Phase 13–19 findings; calling Enterprise analyze.

## Frontend

| Option | Recommendation |
|---|---|
| Embed in `static/ccai` SPA | **Preferred for v1** — same origin, analyst already on research UI |
| Standalone Next.js page | Avoid unless product split required |
| Streamlit Mid-2 | Keep for Report Trust upload/audit only |

UI units: eligibility badge → year pair picker → change summary → contribution table (typed factors) → investigation signals → explanation card with evidence links (path+page). Hedge copy mandatory.

## Upload UX (later)

Reuse Mid-2 Streamlit external audit flow first; only expose Flask multipart upload after normalization bridge exists. Never feed raw OCR numbers into contribution % without verification stamp.
