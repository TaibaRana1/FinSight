# CCAI API Security Report

**Status:** COMPLETE

---

## Controls implemented

1. **GET-only** CCAI namespace (POST → 405)
2. Simulated role gate on every CCAI endpoint
3. Query validation with reject-list for `path` / `filepath` / `pdf_path` / etc.
4. No arbitrary filesystem parameters; PDF refs are allowlisted relative paths only
5. Read-only data access via Phase 1/2 guards (no writes to Phase 13–19)
6. No automatic company promotion or Enterprise tenant auto-mapping
7. No coupling to `/api/analyze` risk scoring or Report Trust calculations
8. No Prisma / DB writes from CCAI handlers
9. Errors return codes/messages without stack traces

---

## Threat mitigations

| Threat | Mitigation |
| --- | --- |
| Path traversal via query | Forbidden parameters + allowlist validation |
| Research artefact overwrite | `readonly_guard` + GET-only API |
| Confusion with fraud scores | Separate namespace + disclaimers |
| Tenant leakage into CCAI | Explicit map only (empty by default) |
| Oversized responses | Pagination max `page_size=100` |

---

## Residual risks (accepted for Phase 3)

- Simulated RBAC is claimable by any client (same as Enterprise demo)
- Flask Mid routes remain open (pre-existing)
- Absolute protection depends on process filesystem permissions outside the app

---

## Non-goals

- PDF byte streaming
- Mutual TLS / OAuth
- Rate limiting (can be added at reverse proxy)
