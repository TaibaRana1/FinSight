# Evaluation and Limitations

Authoritative acceptance: `final_acceptance_audit.md` (**PASS WITH LIMITATIONS**).

## Scope evaluated

| Item | Verified value |
|---|---|
| Companies (Tier A) | 8: FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL |
| Metrics | 15 Stage B–supported financial metrics |
| Comparable YoY changes (Phase 1) | 442 |
| ANOMALOUS (Phase 2) | 25 |
| WATCH (Phase 2) | 47 |
| Explanations (Phase 5) | 72 |
| Impact interpretations (Phase 6) | 72 |
| Insufficient-evidence impacts | 1 (KML FY2024 gross_profit) |

NCL has FY2025 priority anomalies only in the frozen set (no FY2024 priority anomaly rows).

## Regression results (acceptance + finalization baselines)

| Suite | Result |
|---|---|
| Cause Identification Phase 1 | 25 OK |
| Cause Identification Phase 2 | 21 OK |
| Cause Identification Phase 3 | 10 OK |
| Cause Identification Phase 4 | 13 OK |
| Cause Identification Phase 5 | 28 OK |
| Cause Identification Phase 6 | 20 OK |
| Cause Identification Phase 7 E2E | 9 OK |
| CCAI Phase 1–4 / 4.1 | 81 OK |

## SHA256 freeze verification

Phases 1–6 freeze manifests matched live digests at final acceptance (0 mismatches). Finalization recheck (2026-12-07) also **PASS** — 0 mismatches across all Phase 1–6 manifests; no regeneration performed.

## Known limitations (disclose in FYP)

1. **Simulated RBAC** — role is a request claim (`?role=` / `X-FinSight-Role`), not real login or production authorization; no company-level ACL.  
2. **Potential impact ≠ confirmed cause** — Phase 6 directional implications can appear even when Phase 5 is UNRESOLVED; UI now labels this explicitly.  
3. Associations are not causation; partial bridges are incomplete.  
4. No in-app PDF binary viewer (paths shown when stored).  
5. Tier A only; no LLM explanations.  
6. Development Flask server for local demo.  
7. KML display name is ticker-only in the UI.  
8. Separate from CCAI; CCAI shell does not deep-link to Causes.

## Production readiness

**Not production-ready** for multi-user real financial operations. Suitable for supervised academic demonstration with disclosed limitations.
