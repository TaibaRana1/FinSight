# CCAI Phase 4.1 Controlled Remediation

**Not Phase 5.** Fixes and documentation for `docs/ccai/phase4_final_audit/` issues.

## Status vs original audit issues

| Issue | Classification | Status | Evidence |
|---|---|---|---|
| **H1** Peer comparison validity | HIGH | **FIXED** | `ccai-app.js` `compareCompatibility`; tests `TestH1CompareGuardsInFrontend` |
| **H3** Phase 14 evidence 56/177 | HIGH | **DOCUMENTED** (+ clarity **FIXED**) | Derived JSON; API `observation_linkage`; UI banners; no synthetic evidence; frozen CSV unchanged |
| **H2** Simulated RBAC | HIGH | **DOCUMENTED** | `rbac_limitation_and_production_plan.md`; ROLE_REQUIRED still enforced |
| **M1** Mid localhost:3000 | MEDIUM | **FIXED** | Mid templates + `FINSIGHT_ENTERPRISE_ORIGIN`; tests `TestM1MidEnterpriseOrigin` |
| **M2** Null observation semantics | MEDIUM | **FIXED** | `value_semantics` API + `fmtObservationValue`; `TestM2ObservationSemantics` |
| **M3** Hardcoded revenue metric | MEDIUM | **FIXED** | Compare metric select + `?metric=`; contract test |
| **M4** E2E coverage gap | MEDIUM | **DOCUMENTED** (partially addressed) | New 4.1 API/static tests; full browser E2E still deferred |
| **M5** Stale Flask port | MEDIUM | **FIXED** | `flask_port.py` + `app.py` bind check; `TestM5FlaskPortHelper` |
| **L1–L4** Low items | LOW | **DOCUMENTED** | Left non-blocking / deferred |

**BLOCKED:** none for Phase 4.1 scope.

## Tests

**81 passed / 0 failed** — see `test_results.md`.

## Documents in this folder

1. `issue_by_issue_remediation.md`  
2. `files_changed.md`  
3. `before_after_behavior.md`  
4. `test_results.md` (includes new regression tests list)  
5. `remaining_limitations.md`  
6. `updated_research_integrity_assessment.md`  
7. `rbac_limitation_and_production_plan.md`  

## Local demo notes

```bash
# Optional Enterprise link on Mid/CCAI:
set FINSIGHT_ENTERPRISE_ORIGIN=http://127.0.0.1:3000

# If port 5000 is stale:
set FINSIGHT_FLASK_PORT=5001
python app.py

# Regenerate H3 derived report (optional):
python scripts/ccai/phase14_evidence_report.py
```
