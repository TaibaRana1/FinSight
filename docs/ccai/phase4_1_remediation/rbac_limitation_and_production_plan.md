# H2 — Simulated RBAC Limitation & Production Plan

**Status:** DOCUMENTED (not claimed as production security)  
**Scope:** Local / academic demonstration remains outside verified authentication.

## Current behaviour (Phase 3–4.1)

| Item | Detail |
|---|---|
| Mechanism | Client-claimed role via `X-FinSight-Role` or `?role=` |
| Implementation | `scripts/ccai/api/auth.py` |
| Frontend | `static/ccai/ccai-api.js` always sends header; shell `<select>` |
| Valid roles | `admin`, `analyst`, `auditor` — all may **read** CCAI |
| Verification | **None** — any caller who can reach Flask can claim a role |
| UI disclosure | “Demo RBAC claim — not a verified login.” (`templates/ccai/app.html`) |
| API meta | `auth_model: simulated_client_selected_role` |

This matches Enterprise’s demo role convention and is **acceptable only** for a strictly local FYP demonstration where the operator already controls the machine.

## What we did **not** do in Phase 4.1

- Did not add password/SSO login  
- Did not claim production security  
- Did not weaken role gates (ROLE_REQUIRED still enforced)

## Production implementation plan (future — not Phase 4.1)

1. **Identity provider** — session cookie or OIDC/SSO; never trust a client-selected role header alone.  
2. **Server-side session** — map authenticated principal → role entitlements in a signed server store.  
3. **Authorize by resource** — e.g. auditor read-only, analyst research read, admin ops; deny by default.  
4. **TLS + hardened WSGI** — no Flask development server on a public interface.  
5. **Audit log** — record principal, role, finding/evidence IDs accessed.  
6. **Remove or ignore** client `X-FinSight-Role` in production builds (or accept only as a debug override behind a feature flag on localhost).  
7. **Separate demo profile** — keep simulated RBAC available only when `FINSIGHT_AUTH_MODE=demo`.

Until the above ships, CCAI must be described as **demo RBAC**, not production authentication.
