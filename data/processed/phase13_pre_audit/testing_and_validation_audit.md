# Testing and Validation Audit

**Rule followed:** Only report pass/fail for suites actually executed in this audit session.

---

## 1. Tests executed (this audit)

| Suite | Command / location | Result | Notes |
| --- | --- | --- | --- |
| Root POC | `python -m pytest test_pipeline.py -q` | **5 passed** | Fictional sample_data pipeline |
| Mid-1 | `python -m pytest finsight_mid1part/tests -q` | **33 passed** | SEC/sample Mid-1 logic + Flask integration |
| Mid-2 | `python -m pytest "FinSight Final iteration/tests" -q` | **51 passed** | SYS Mid-2 core, dual-basis ratios, PDF extract, blocker fixes |
| Enterprise DBSCAN sample | `npm run test:dbscan-agents` (enterprise/) | **PASS** (`PASS dbscan-agents integration`) | Demo ledger anomaly clustering — **not** research CCAI |
| Phase 7–12 runners | Not re-executed end-to-end | **Not Executed** | Stored artifacts inspected instead |
| Enterprise full `test:ci` | Not run (long multi-suite) | **Not Executed** | Exists in package.json / CI config |

---

## 2. What existing tests actually verify

### Covered well

- Mid-1 claim/metric/Flask paths
- Mid-2 SYS verification, dual reporting basis ratios, selected PDF extraction
- Root POC template mismatch / trust pipeline on fictional data
- Enterprise demo engine unit scripts (when run in CI): DBSCAN, agents, ledger parse, SYS snapshot freshness vs Mid-2 reference JSON

### Not covered (critical for Phase 13)

| Untested area | Risk |
| --- | --- |
| Peer compatibility gates vs canonical readiness | Peer Excluded companies could be scored after rewiring |
| Cross-statement calculations on expanded data | Silent wrong pairs / basis mixes |
| Temporal continuity (non-consecutive years) | False YoY if mis-indexed |
| Missing financial data skip vs impute | Fabrication risk |
| Accounting-basis mismatches | Invalid peer/cross comparisons |
| Evidence traceability on expanded obs | Broken page links |
| Duplicate findings across engines | Double-counting in demos |
| Canonical readiness enforcement unit tests | Freeze ignored |
| Phase 7/8 statistical thresholds sensitivity | Already shown fragile in Phase 10 artefacts but not CI-gated |
| KAPCO/NRL/SEARL participation matrix | Regression of reconciliation decisions |

---

## 3. Phase-internal validation (stored, not re-run here)

These are **artefacts from prior phase runs**, not pytest CI:

| Artefact | Claimed checks | This audit treatment |
| --- | --- | --- |
| `phase9/validation_checks.csv` | provenance match, no fraud score, etc. | Inspected file contents — all `pass` rows present |
| `phase10/*` reproducibility / Jaccard | Experiment A–E CSVs | Inspected existence and prior audit docs; **Not re-executed** |
| `phase12b_reconciliation/reconciliation_validation.csv` | 15 checks | Previously produced; all pass (inspected) |
| Phase 7/8 `synthetic_test_results.csv` | Software sanity | Present; separate from real results |

---

## 4. CI configuration (inspected, not triggered)

`.github/workflows/ci.yml` runs Flask Mid-1 pytest, Mid-2 pytest, and Enterprise `npm run test:ci` + build.

**Absent from CI:** `run_phase7_*` … `run_phase12b_*`, readiness reconciliation, expanded integrity.

---

## 5. Required new tests before/during Phase 13

1. Unit: canonical CSV loader rejects missing columns; 34-company count.
2. Unit: participation matrix — KAPCO/SEARL peer=no; NRL peer=yes; ADMM all=no; ILP/LUCK evid=yes analytic=no.
3. Unit: peer group builder never mixes bases/industries; skips participate_peer=no.
4. Unit: cross engine uses canonical CROSS_PAIRS; skips participate_cross=no; missing ≠ inconsistency.
5. Unit: historical detector refuses non-consecutive years; skips participate_historical=no.
6. Integration: evidence rows for each new finding include observation_id + pdf_page from expanded obs.
7. Regression: Phase 6 path still reproducible if retained as baseline experiment.
8. Negative tests: empty peer group, MAD=0, zero prior denominator, unit_unknown companies.

---

## 6. Verdict

Automated tests **pass** for Mid-1/Mid-2/POC stacks executed here, but those stacks **do not validate** Cross-Company Financial Anomaly Intelligence on the expanded PSX dataset. Research detection quality today relies on offline phase artefacts and Phase 10 robustness CSVs — **not** continuous CI. Phase 13 must add research-specific tests or remain under-validated.
