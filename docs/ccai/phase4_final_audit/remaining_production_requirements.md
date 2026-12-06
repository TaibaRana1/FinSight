# Remaining Production Requirements

CCAI is **demo-complete**, not production-complete. Before any production-like deployment:

1. **Replace simulated RBAC** with verified identity (SSO/session) and real authorization on `/api/ccai/*` and `/ccai`.  
2. **TLS termination** and hardened WSGI (not Flask development server).  
3. **CORS / origin policy** if Enterprise and Flask remain split hosts — explicit allowlist; no wildcard with credentials.  
4. **Env-based Mid Enterprise URLs** (remove hardcoded `localhost:3000`).  
5. **Rate limiting / abuse controls** on read APIs (research corpus is sensitive IP).  
6. **Audit logging** of CCAI access (who viewed which finding/evidence).  
7. **Secure PDF viewer** (if required) bound to Phase 1 allowlist — never arbitrary paths.  
8. **Process supervision** to avoid stale multi-listener port collisions on Windows demos.  
9. **Browser E2E** for auth failure, empty filters, and compare guardrails.  
10. **Content security policy** for SPA shell.

None of the above were implemented in this audit (no Phase 5 start).
