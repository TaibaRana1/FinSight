# CCAI Phase 3 API Architecture

**Status:** COMPLETE  
**Host:** Flask application (`app.py` on port 5000)  
**Namespace:** `/api/ccai/*` (GET only)

---

## 1. Why Flask

Phase 2 `CcaiDataAccess` is Python. Mounting CCAI on Flask:

- Avoids duplicating research joins in TypeScript
- Keeps CCAI off Enterprise `/api/analyze` and Prisma
- Leaves Report Trust Mid-1/Mid-2 routes unchanged aside from blueprint registration

Enterprise Next.js remains Fraud & Transaction Intelligence only.

---

## 2. Request flow

```text
Client
  → Flask /api/ccai/<endpoint>
    → simulated RBAC (X-FinSight-Role or ?role=)
    → query validation
    → CcaiDataAccess / Phase 2 services
    → frozen Phase 13–19 artefacts + derived indexes (read-only)
```

---

## 3. Modules

| Path | Role |
| --- | --- |
| `app.py` | Registers `create_ccai_blueprint()` |
| `scripts/ccai/api/` | Blueprint, auth, validators, routes |
| `scripts/ccai/service_boundary.py` | `CcaiDataAccess`, `get_data_access()` |
| Phase 2 services | Findings / evidence / observations / coverage / registry |

---

## 4. Isolation guarantees

- No writes to Phase 13–19 / catalogues / PDFs
- No POST/PUT/PATCH/DELETE under `/api/ccai`
- No `/api/analyze` changes
- No Prisma mutations
- No `/ccai` frontend route
- No PDF streaming endpoint

---

## 5. Response envelope

Success: `{ "success": true, "data": ..., "meta": ... }`  
Error: `{ "success": false, "error": { "code", "message", "details?" } }`
