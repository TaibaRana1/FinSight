# FinSight Report Validation

**Purpose:** Claim-by-claim verification of the research report pack against implementation and data.  
**Method:** Recalculate key counts from CSVs/filesystem; confirm code paths exist; flag discrepancies.  
**Authority rule:** When documentation and implementation disagree, **implementation/data win**.

---

## 1. Critical claims checklist

| Claim | Support | Status |
| --- | --- | --- |
| 127 annual PDFs on disk | `Path('data/raw').rglob('*.pdf')` | **Verified** |
| 34 research inventory companies | Stage B `corrected_company_inventory.csv` | **Verified** |
| 33 usable companies after Stage B | `remediation_manifest.json` | **Verified** |
| 8154 Stage B observation rows | `len(corrected_observations.csv)` | **Verified** |
| 3694 usable current abs-PKR obs | Stage B manifest | **Verified** |
| 28 distinct metrics | Counter on Stage B `metric_name` | **Verified** |
| Canonical peer/cross/hist/evidence 23/31/25/33 | `canonical_capability_readiness.csv` Counter | **Verified** |
| Phase 13: 313 = 144+102+67 | `unified_findings` + summary | **Verified** |
| Phase 13 evidence 717 | `finding_evidence.csv` / summary | **Verified** |
| Phase 14: 177 peer anomalies | `is_anomaly==yes` on peer results | **Verified** |
| Phase 15: 777 corrections, 18 quarantines | manifest + quarantine CSV | **Verified** |
| Phase 17: 52 findings (26/7/19) | `new_findings.csv` Counter | **Verified** |
| Phase 18: 15/15 recovered; 52/52 overlay | Phase 18 artefacts | **Verified** |
| Phase 19: 347/109/86 quality rows; 897 pairs; 191 cross-detector; 15 experiments | Phase 19 CSVs | **Verified** |
| Peer stats Z=2, MZ=3.5, IQR=1.5 | `statistics.py` constants | **Verified** |
| Eight ratio formulas | `RATIO_SPECS` in `prepare_phase6_canonical_datasets.py` | **Verified** |
| R1–R6 implemented; R5 is proxy | `cross_statement/rules.py` | **Verified** |
| Phase 18 root cause = basis mismatch | `detect.py` + Phase 18 reports | **Verified** |
| Enterprise not wired to Phase 13–19 CSVs | `enterprise` analyze/ledger APIs + page.tsx inspection | **Verified** (no imports of phase CSVs found in UI path) |
| No fraud precision/recall reported | Phase 19 policy + report text | **Verified** |
| Visual PDF re-inspection in 18–19 | Phase 18/19 reports say not performed | **Verified** |

---

## 2. Known discrepancies (documented, not hidden)

| Issue | Detail | Report handling |
| --- | --- | --- |
| Metadata companies = 20 vs research = 34 | Different artefacts | Explicitly warned |
| PDF ticker set includes PSO; inventory includes ADMM | Membership ≠ despite both counting 34 | Dataset doc + inventory CSV |
| Phase 14 OIDs may be empty on some standalone peers | Phase 18 fixed code + Phase 17 overlay; did not rewrite Phase 14 CSV | Limitations |
| “Fraud detection” language in Enterprise UI comments | Product marketing vs research claims | Architecture separates tracks |
| `reports.csv` 103 vs 127 PDFs | Metadata incomplete vs filesystem | Both reported |

---

## 3. Claims that could not be independently re-verified in this documentation pass

| Claim | Reason |
| --- | --- |
| Every PDF page citation matches ink on paper | Would require visual inspection / sampling protocol—not run here |
| Economic materiality of each anomaly | Requires domain expert review |
| Enterprise `npm run test:ci` current green status | Not re-executed in this documentation session (suite exists) |
| Live PSX download URLs still resolve | Network collection not re-run |
| Exact Mid-2 SYS numerical snapshot freshness | Outside CCAI count audit; SYS file left untouched per instructions |

---

## 4. Artefacts produced in `docs/research_report/`

1. `FinSight_Complete_Research_Report.md`  
2. `FinSight_Dataset_Documentation.md`  
3. `FinSight_Methodology_and_Algorithms.md`  
4. `FinSight_System_Architecture.md`  
5. `FinSight_Experimental_Results.md`  
6. `FinSight_Research_Limitations_and_Future_Work.md`  
7. `FinSight_Research_Report_Source_Inventory.csv`  
8. `FinSight_Report_Validation.md` (this file)  
9. Supporting: `company_inventory_authoritative.csv`, `component_inventory.csv`

---

## 5. Preservation checks

- Phases 13–19 data directories were **not modified** by this documentation task.  
- `FinSight Final iteration/data/reference/SYS_independent_reference.json` was **not written** by this task.  
- No git commit/push performed.

---

## 6. Academic review readiness

The report pack is **ready for academic review as as-built documentation**, provided reviewers:

1. Treat Track A (PSX CCAI) as the research core for Cross-Company Financial Anomaly Intelligence.  
2. Treat Enterprise/Mid as related FYP engineering demos, not as proof that Phase findings are interactive in UI.  
3. Accept the explicit non-fraud, non-F1 evaluation boundary.
