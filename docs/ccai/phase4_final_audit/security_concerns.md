# Security Concerns

## HIGH

### Simulated client-selected role (H2)

- **Mechanism:** `X-FinSight-Role` or `?role=` (`scripts/ccai/api/auth.py`).  
- **Frontend:** Always sends header; defaults to `analyst` (`ccai-api.js`).  
- **Effect:** Anyone who can reach Flask can read all CCAI research GETs by claiming a role.  
- **Honest labelling:** Shell + `auth_meta.auth_model = simulated_client_selected_role`.  
- **Not acceptable for production** without real authentication/authorization.

## MEDIUM / operational

- Research PDFs are **referenced**, not streamed — reduces arbitrary file read risk (Phase 1 allowlist still backend-enforced on evidence resolve).  
- Absolute filesystem paths not exposed on evidence public payload (relative paths only).  
- No CCAI write methods registered.

## LOW

- Mid templates hardcode Enterprise localhost URL (information disclosure of local topology only).  
- SPA XSS surface mitigated by `esc()` for interpolated strings; trust boundary remains “API JSON is trusted research data.”

## VERIFIED safe relative to Phase 4 brief

- No API secrets in `NEXT_PUBLIC_*` CCAI origin (origin only).  
- No Prisma / analyze bypass introduced.  
- No unrestricted PDF URL openers in UI.
