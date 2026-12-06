# Final Pre-Implementation Assessment (Phase 13)

**Audit mode:** Inspection only — no source/dataset modifications.  
**Date context:** 2026-12-06  
**Authoritative readiness:** `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`

---

## 1. What has FinSight already accomplished?

- Built a real PSX annual-report collection and extraction path into structured financial observations.
- Locked a Phase 6 canonical baseline (~20 companies, 6209 observations) with ratios and YoY temporal features.
- Expanded to **34 companies / 8136 observations** across multiple industries (Phase 12A) without overwriting Phase 6.
- Produced capability readiness audits and a **reconciled canonical freeze** (18 Ready / 13 Partial / 3 Not Ready; peer 23 / cross 31 / hist 25 / evid 33).
- Implemented offline **peer-relative** unusualness detection (Phase 7: LOO Z / modified-Z / IQR).
- Implemented offline **cross-statement** rule checks (Phase 8: R1–R6, R5 stubbed).
- Implemented **evidence-linked explanations** for Phase 7/8 findings (Phase 9) with observation IDs and PDF page fields.
- Ran offline robustness evaluation (Phase 10) and coverage corrections (Phase 11).
- Separately shipped Mid-1/Mid-2 verification demos and an Enterprise ledger “Smart Audit” UI — **not** the research CCAI path.

---

## 2. What is genuinely working?

| Area | Working evidence |
| --- | --- |
| Extraction → Phase 6 tables | Files present; used by P7/P8 |
| Expanded dataset build | 34 cos / 8136 obs on disk |
| Canonical readiness freeze | 34-row CSV; reconciliation validation passed |
| Phase 7 on Phase 6 cement/textile ratios | 472 scored / 144 anomalies / 14 companies; real (non-synthetic) results |
| Phase 8 on Phase 6 observations | 600 rows / 59 flags / 17 companies; missing→insufficient not fabricated |
| Phase 9 provenance chain | 471 evidence rows; blank pdf_page=0; stored validation passes |
| Mid-1 / Mid-2 / POC tests (executed) | 5 + 33 + 51 pytest passed |
| Enterprise DBSCAN sample test (executed) | PASS (demo stack only) |

---

## 3. What is partially working?

- **Peer detection:** algorithm works, but only on Phase 6 two-sector subset; weak small-n statistics; not canonical-gated; not expanded.
- **Cross-statement detection:** useful heuristics, but uncalibrated thresholds; R5 dead; pair catalog ≠ Phase 13 freeze; Phase 6 only.
- **Explanations:** genuinely tied to findings for Phase 6-backed anomalies; not visually PDF-verified; not UI-connected; not ready for expanded findings until rewired.
- **Historical capability:** readiness labels exist; YoY features exist; **detection does not**.
- **Partially Ready companies:** labeled correctly in canonical CSV; runtime does not branch on per-capability flags.

---

## 4. What is incomplete?

- Phase 13 detection engine itself (**absent**).
- Canonical readiness **consumption** by any detector.
- Historical anomaly detector.
- Expanded-data peer/cross runs.
- Research pytest/CI for CCAI.
- UI for multi-company research findings.
- Visual PDF page verification at scale.
- PPE/capex inconsistency capability (R5).

---

## 5. What is incorrect or potentially misleading?

1. Treating Phase 7 “14 companies evaluated” or Phase 8 “17 companies” as full FinSight/34-company CCAI coverage.
2. Treating readiness participation counts as proof that detection already runs for those companies.
3. Using Audit A (20 Ready) or Audit B (17 Ready) instead of canonical (18/13/3).
4. Equating Enterprise DBSCAN “anomalies” or Mid-2 SYS verification with cross-company PSX anomaly intelligence.
5. Interpreting Phase 7 ~30% flag rate as widespread fraud-like findings (no fraud labels; small peers).
6. Citing `temporal_checker.py` as financial historical anomaly detection.
7. Assuming `peer_groups.csv` drives Phase 7 (it is not loaded).
8. Surfacing `extraction_confidence` as explanation confidence.

---

## 6. What is missing for the research objectives?

| Objective | Gap |
| --- | --- |
| Peer unusualness vs compatible peers | Expanded+canonical-gated peer run; multi-industry groups |
| Cross-statement inconsistencies | Canonical pair catalog + expanded run; R5 unresolved |
| Unusual changes across years | **Entire historical detector** |
| Indicator contribution investigation | Beyond listing flagged metrics |
| Evidence-grounded explanations | Rewire to new findings + sample visual page audit |

---

## 7. What should be fixed first?

1. Eligibility module reading **only** the canonical CSV.  
2. Expanded observation/ratio access for detectors.  
3. Peer v13 with gates (especially KAPCO/SEARL peer=no).  
4. Cross v13 with canonical pairs + gates (NRL Ready path).  
5. Historical v13 (new).  
6. Phase 9 reuse + validation tests.

Do **not** first rebuild Enterprise UI or rewrite Phase 7 statistics math.

---

## 8. What should Phase 13 actually implement?

An offline **Financial Anomaly Detection Engine** that:

- Consumes expanded financial data + `canonical_capability_readiness.csv`
- Runs peer-relative, cross-statement, and **new** historical detectors under participation flags
- Emits findings + exclusions + methodology under `data/processed/phase13/`
- Reuses Phase 9 for evidence-grounded explanations
- Does **not** classify fraud or give investment advice
- Preserves Phase 4–6 / 12A / 12B / reconciliation outputs

Optional later: read-only results viewer; Phase 10-style sensitivity re-run.

---

## 9. Is the current system ready for Phase 13 implementation?

**Ready to start implementation: yes.**  
**Ready to claim Phase 13 complete: no.**

Prerequisites that **are** in place:

- Expanded dataset
- Canonical readiness freeze
- Reusable Phase 7/8/9 code
- Clear non-goals and known failure modes (Phase 10)

Prerequisites that **are not** in place:

- Runtime eligibility enforcement
- Expanded detection outputs
- Historical detector
- Research automated tests for the above

---

## 10. Realistic remaining work before a complete FYP demonstration

**Minimum credible demo (offline):**

- Peer + cross on expanded eligible companies with canonical gates
- Historical detector on `participate_historical=yes`
- Phase 9-style explanations for a curated finding set
- Documented exclusions (ADMM/ILP/LUCK; peer-Excluded industries)
- Sample manual PDF page checks for demo findings
- Explicit “not fraud classification” framing

**Effort character:** primarily integration + one new detector + tests/docs — **not** greenfield statistics, and **not** a UI rewrite.

**Still out of scope for a honest FYP claim:** calibrated fraud probabilities, full visual PDF audit of all pages, production UI parity with research, or peer inference quality equal to large-sample finance literature.

---

## Bottom line

FinSight’s research spine is real but **split**: strong data/readiness work and solid Phase 6-based prototype detectors/explanations, versus an expanded 34-company universe that is labeled for detection but not yet detected. Phase 13 should **extend and gate** existing engines—not rebuild them—and must add the missing **historical** detector while refusing to treat demo/UI stacks as CCAI evidence.
