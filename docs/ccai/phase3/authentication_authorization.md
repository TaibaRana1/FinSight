# CCAI Authentication & Authorization

**Status:** COMPLETE

---

## Model

CCAI reuses the **Enterprise simulated RBAC** convention:

- Client claims a role string: `admin` | `analyst` | `auditor`
- Claim is **not** a verified login identity
- Mid-1/Mid-2 Flask routes remain unauthenticated (unchanged)

### How to send the role

1. Header: `X-FinSight-Role: analyst` (preferred)
2. Query: `?role=analyst`

---

## Policy

| Condition | HTTP | Code |
| --- | ---: | --- |
| Missing role | 400 | `ROLE_REQUIRED` |
| Invalid role string | 400 | `INVALID_ROLE` |
| Valid role | proceed | — |

All three demo roles may **view** CCAI (`view_ccai_research` equivalent).  
No CCAI write permission exists; only GET routes are registered.

---

## Notes

- This is intentional demo RBAC aligned with `enterprise/.../rbac.ts`
- Production hardening (sessions, OIDC, API keys) is out of Phase 3 scope
- Ledger company tokens are **not** used for CCAI and do not grant research access
- Explicit Enterprise tenant↔ticker maps remain empty unless configured in Phase 2 config
