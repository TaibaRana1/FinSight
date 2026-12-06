# Phase 4.1 — Issue-by-Issue Remediation Report

Controlled remediation of `docs/ccai/phase4_final_audit/` findings. **Not Phase 5.**

## H1 — Peer comparison validity — FIXED

**Before:** Any 2–4 CCAI tickers could be compared; only year/basis intersection checked.  
**After:** `compareCompatibility` in `static/ccai/ccai-app.js` requires same `industry` **or** `peer_sector`, shared years, shared bases, min 2 companies; blocks cross-industry selection at chip-click and at result build. Peer pool size warning when registry peers &lt; 3. Insufficient analysis-value coverage warned. No silent unrelated compares.

## H3 — Phase 14 evidence 56/177 — DOCUMENTED (+ UI/API clarity FIXED)

**Investigation result (EXPECTED historical limitation, not Phase 4 defect):**

| Slice | Count |
|---|---:|
| Phase 14 anomaly findings | 177 |
| Non-empty `source_observation_ids` | 56 (all **consolidated**) |
| Empty OIDs | 121 (all **standalone**) |

- Frozen CSV `data/processed/phase14/peer_anomaly_results.csv` was **not** rewritten.  
- CCAI `evidence_available` for Phase 14 == presence of OIDs (see `findings_service._load_phase14`).  
- Phase 18 did not backfill Phase 14 CSVs (already noted in provenance `oid_limitation`).  
- **No synthetic evidence** created.

**Remediation artefacts:**

- Derived report: `data/ccai/derived/phase14_observation_linkage_v1.json`  
- Generator: `scripts/ccai/phase14_evidence_report.py`  
- API: `observation_linkage` on findings; `phase14_observation_linkage` on findings meta + coverage  
- UI: “OIDs absent (historical)” pill; Phase 14 banner on findings + coverage section  

## H2 — Simulated RBAC — DOCUMENTED

See `rbac_limitation_and_production_plan.md`. Demo disclosure retained; production plan documented; no false production claims.

## M1 — Mid localhost:3000 — FIXED

Mid-1/Mid-2 use Jinja `enterprise_origin` from `FINSIGHT_ENTERPRISE_ORIGIN` (same helper as CCAI). Button omitted when unset. No hardcoded `localhost:3000` in Mid templates.

## M2 — Null observation semantics — FIXED

API adds `value_semantics` (`_observation_value_semantics` in `routes.py`). UI `fmtObservationValue` labels missing / comparative / observed-only / analysis PKR. Null never shown as zero.

## M3 — Hardcoded revenue metric — FIXED

Compare UI includes metric `<select>` (`COMPARE_METRICS`); URL `?metric=` persisted.

## M5 — Stale Flask port — FIXED

`scripts/ccai/flask_port.py` + `app.py` `__main__` exits with clear guidance when port cannot bind; `FINSIGHT_FLASK_PORT` / `FINSIGHT_FLASK_HOST` supported.

## M4 — E2E coverage — PARTIALLY ADDRESSED

Added `scripts/ccai/test_phase4_1_remediation.py` for linkage, semantics, Mid env, port helper, compare guards (source contract), module smoke. Full browser E2E still deferred (not Phase 5).

## LOW items from audit

| ID | Status |
|---|---|
| L1 dead loop | Unchanged (non-blocking) |
| L2 `\|\| 0` chart | Unchanged (live keys always present) |
| L3 dual evidence shapes | Unchanged |
| L4 PDF viewer | Deferred by design |
