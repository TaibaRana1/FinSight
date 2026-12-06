# Phase 13–19 Research Source-of-Truth Map

**Status:** COMPLETE  
**Rule:** Do not sum Phase 13 / 14 / 17 finding counts as unique anomalies — they are **separate corpora**.

---

## 1. Authority hierarchy

| Priority | Artefact | Role |
| ---: | --- | --- |
| 1 | Phase docs + validation_checks in each phase folder | Decide canonicity within a phase |
| 2 | `docs/research_report/FinSight_Dataset_Documentation.md`, `FinSight_Experimental_Results.md`, `FinSight_System_Architecture.md` | Cross-phase narrative authority |
| 3 | `docs/research_report/company_inventory_authoritative.csv` | Research company rollup |
| 4 | `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv` | Frozen detector gates |
| 5 | `phase15_dataset_remediation/stage_b/corrected_observations.csv` | Authoritative observations post-remediation |

---

## 2. Per-phase summary

### Phase 13 — Canonical multi-detector CCAI run

| Item | Value |
| --- | --- |
| **Purpose** | Peer-relative + cross-statement (R1–R6) + historical YoY under frozen eligibility; unified explained findings with evidence |
| **Directory** | `data/processed/phase13/` |
| **Canonical findings** | `unified_findings.csv` (**313** explained findings) |
| **Raw detector grids** | `peer_anomaly_results.csv`, `cross_statement_results.csv`, `historical_anomaly_results.csv` |
| **Anomaly subsets** | Peer `is_anomaly=yes` → 144 in unified; Cross → 102; Hist → `historical_anomalies.csv` (67) |
| **Evidence** | `finding_evidence.csv` (717) |
| **Explanations** | `explanations.csv` |
| **Attribution / relationships** | `indicator_attribution.csv`, `finding_relationships.csv` (184 explanation-level) |
| **Observations used** | Pre–Stage B: `data/processed/expanded/financial_observations.csv` (via `derived/observations_pointer.txt`) |
| **Validation** | `validation_checks.csv` — 21 pass / 0 fail (`phase13_run_summary.json`) |
| **Exclusions** | `eligibility_exclusions_all.csv`, per-detector exclusion CSVs |
| **Limitations** | `phase13_methodology.md`, `phase13_evaluation_report.md` |

### Phase 14 — Canonical expanded peer corpus (separate)

| Item | Value |
| --- | --- |
| **Purpose** | Peer-only re-score with standalone harmonization; primary n≥4 + extended n=3 |
| **Directory** | `data/processed/phase14/` |
| **Canonical peer findings** | `peer_anomaly_results.csv` with `is_anomaly=yes` → **177** |
| **Comparison** | `phase13_vs_phase14_comparison.csv` |
| **Does not overwrite** | Phase 13 files |
| **Validation** | `validation_checks.csv` |
| **Limitations** | `phase14_methodology.md`, `phase14_evaluation_report.md` |

**Discrepancy:** Phase 13 peer anomalies (144) ≠ Phase 14 (177). **Both retained as separate corpora.** Phase 14 is canonical for expanded peer methodology; Phase 13 `unified_findings.csv` remains canonical for the frozen multi-detector catalogue.

### Phase 15 — Dataset remediation

| Item | Value |
| --- | --- |
| **Purpose** | Unit correction (ILP/LUCK), LUCK quarantine/rebind, authoritative observation store |
| **Directory** | `data/processed/phase15_dataset_remediation/` |
| **Authoritative observations** | `stage_b/corrected_observations.csv` (**8154**) |
| **Correction evidence** | `stage_b/source_evidence.csv` |
| **Company inventory** | `stage_b/corrected_company_inventory.csv` (34) |
| **Quarantine** | `stage_b/luck_misextraction_quarantine.csv` |
| **Exclusions** | `stage_b/exclusion_decisions.csv` (ADMM shell, PSO catalogue-only, LUCK note revenue) |
| **Verification** | `stage_b_verification/` (`validation_summary.json` = SAFE) |
| **Does not modify** | Phase 4–14 finding files or raw PDFs |

### Phase 16 — Readiness reassessment

| Item | Value |
| --- | --- |
| **Purpose** | Data-supported participation vs frozen gates; **no** finding regeneration; **no** auto-promotion |
| **Directory** | `data/processed/phase16_readiness/` |
| **Company readiness** | `company_readiness.csv` (34) |
| **Peer cells** | `peer_cells_harmonized.csv`, `peer_cells_raw_basis.csv` |
| **Deltas** | `eligibility_changes.csv`, `baseline_comparison.csv` |
| **Exclusions** | `exclusion_register.csv` |
| **Report** | `readiness_report.md` |

### Phase 17 — Experimental ILP/LUCK evaluation

| Item | Value |
| --- | --- |
| **Purpose** | Controlled experimental promotion (overlay only); 52 experimental findings |
| **Directory** | `data/processed/phase17_experimental_evaluation/` |
| **Experimental findings** | `new_findings.csv` (**52**) |
| **Evidence / explanations** | `experimental_finding_evidence.csv`, `experimental_explanations.csv` |
| **Eligibility overlay** | `experimental_eligibility_overlay.csv` (**not** rewrite of canonical readiness) |
| **Gate decisions** | `company_gate_decisions.csv` |
| **Limitations** | `limitations.md`, `experimental_methodology.md` |

### Phase 18 — Evidence lineage repair (view layer)

| Item | Value |
| --- | --- |
| **Purpose** | Recover 15/15 missing observation IDs on Phase 17 standalone peer findings |
| **Directory** | `data/processed/phase18_evidence_lineage/` |
| **Remediated copies** | `remediated_findings.csv`, `observation_mapping.csv` |
| **Does not modify** | Phase 13–17 on-disk finding CSVs |
| **Completeness view** | Phase 17 evidence + Phase 18 overlay → 52/52 complete |

### Phase 19 — Independent research evaluation

| Item | Value |
| --- | --- |
| **Purpose** | Quality audit, cross-corpus relationships, robustness, severity heuristics — **no new detections** |
| **Directory** | `data/processed/phase19_research_evaluation/` |
| **Quality tables** | `peer_detection_quality.csv`, `cross_statement_quality.csv`, `historical_detection_quality.csv` |
| **Relationships** | `finding_relationships.csv` (**897** finding-level pairs) |
| **Limitations** | `evaluation_limitations.md`, `duplicate_overlap_analysis.md` |
| **Checksums** | Frozen 13–18 artefacts preserved |

**Discrepancy:** Phase 13 relationships (184, explanation-level) vs Phase 19 (897, finding-level across corpora). **Phase 19 is evaluation-wide relationship authority; Phase 13 remains explanation-level authority inside the unified catalogue.**

---

## 3. Explicit answers (required investigation)

### 1. Canonical findings?

| Corpus | File |
| --- | --- |
| Multi-detector explained | `phase13/unified_findings.csv` |
| Expanded peer | `phase14/peer_anomaly_results.csv` (`is_anomaly=yes`) |
| Experimental ILP/LUCK | `phase17_experimental_evaluation/new_findings.csv` |

### 2. Financial observations?

| Scope | File |
| --- | --- |
| **Authoritative (post-remediation)** | `phase15_dataset_remediation/stage_b/corrected_observations.csv` |
| Frozen Phase 13 input | `data/processed/expanded/financial_observations.csv` |
| Phase 17 analytic slice | `phase17_experimental_evaluation/derived/experimental_observations.csv` |

### 3. Supporting evidence?

- `phase13/finding_evidence.csv`
- `phase15_dataset_remediation/stage_b/source_evidence.csv`
- `phase17_experimental_evaluation/experimental_finding_evidence.csv` + Phase 18 `observation_mapping.csv` / `remediated_findings.csv`

### 4. Explanations?

- `phase13/explanations.csv` + narrative columns on detector rows
- `phase17_experimental_evaluation/experimental_explanations.csv`

### 5. Peer-group information?

- `peer_group_id` / `peer_company_ids` in peer result CSVs (13/14/17)
- `peer_comparison_dataset.csv` (13/14), `experimental_peer_comparison.csv` (17)
- `phase16_readiness/peer_cells_harmonized.csv`, `industry_peer_readiness.csv`
- `phase14/peer_group_opportunities.csv`

### 6. Company coverage & readiness?

- `docs/research_report/company_inventory_authoritative.csv`
- `phase15_.../stage_b/corrected_company_inventory.csv`, `company_year_coverage.csv`, `company_eligibility.csv`
- `phase16_readiness/company_readiness.csv`
- `phase12b_reconciliation/canonical_capability_readiness.csv`
- `phase17_.../experimental_eligibility_overlay.csv`

### 7. Validation & quarantine?

- Per-phase `validation_checks.csv`
- `phase15_.../stage_b/luck_misextraction_quarantine.csv`, `exclusion_decisions.csv`
- `phase15_.../stage_b_verification/*`
- `phase16_readiness/exclusion_register.csv`
- `phase19_.../evidence_quality_audit.csv`

### 8. Experimental limitations?

- `phase17_.../limitations.md`
- `phase19_.../evaluation_limitations.md`
- `docs/research_report/FinSight_Research_Limitations_and_Future_Work.md`
- Phase 13/14 methodology + evaluation reports; Phase 15/16/18 completion reports

### 9. Eligible source PDFs?

Referenced on observation/evidence rows (no separate global allowlist file yet):

- `source_pdf_relative_path` / `pdf_relative_path`
- Pattern: `data/raw/psx/{industry}/{TICKER}/annual/FY{year}.pdf` or `data/raw/company_expansion/...`

### 10. Connecting identifiers?

`company_id` (= ticker) + `financial_year` + `reporting_basis` + `observation_id` / `source_observation_id` + `source_finding_id` (`ANOM_` / `CS_` / `HIST_`) + `explanation_id` (`EXP_`) + `pdf_relative_path` + `pdf_page`.

---

## 4. Finding-type → authoritative source

| Finding type | Authoritative file | Phase |
| --- | --- | ---: |
| `peer_relative_anomaly` (multi-detector catalogue) | `phase13/unified_findings.csv` | 13 |
| `peer_relative_anomaly` (expanded peer) | `phase14/peer_anomaly_results.csv` | 14 |
| Cross-statement R1–R6 | `phase13/unified_findings.csv` (+ `cross_statement_results.csv`) | 13 |
| Historical YoY | `phase13/unified_findings.csv` (+ `historical_anomalies.csv`) | 13 |
| Experimental peer/cross/hist | `phase17_.../new_findings.csv` | 17 |
| Evaluation labels only | `phase19_.../*_quality.csv`, `severity_audit.csv` | 19 |

---

## 5. Known exclusions / quarantines (verified)

| Decision ID | Subject | Outcome |
| --- | --- | --- |
| `EX_ADMM_SHELL` | ADMM | In 34-row shell; 0 obs; 0 PDFs; all detectors blocked |
| `EX_PSO_CATALOGUE_ONLY` | PSO | Outside expanded 34; PDFs exist; not merged (revenue gate) |
| `EX_LUCK_NOTE_REVENUE` | LUCK consolidated revenue | Quarantine + PDF rebind |
| Phase 16 ILP/LUCK | readiness | Data may support participation; **manual review only — no auto-promote** into canonical gates |
| Phase 17 | ILP/LUCK | Experimental overlay only |

---

## 6. Baseline SHA-256 (Phase 1 freeze check)

| File | SHA-256 |
| --- | --- |
| `phase13/unified_findings.csv` | `30B1AB6DFBA4321A01D1F3CD56DAB401F4E5264D6CDB6AF6D684C1DEF46E45D9` |
| `phase13/finding_evidence.csv` | `DC2950E6BC40182AA2C54038F0183305BF9684BA36B8FC93DFFF9C95FCE2E0DA` |
| `phase14/peer_anomaly_results.csv` | `62A6BF45B2BF07FB16EF24EFEEBF2AF81DCB98CADFD7264E287B1EB70C66D9CC` |
| `phase15_.../corrected_observations.csv` | `5E5C083C107C5162ED9A8990C4AE550BEF7F2EAA2BDBADAC6B8D352501BB2228` |
| `phase16_readiness/company_readiness.csv` | `F7F39EC886D024CF8E276AA11800E8F8B27F693D44933EAB5C5A2EB9B7F11682` |
| `phase17_.../new_findings.csv` | `54CDAEF135346B8E1FB322F2A5B127A8F13BA09EB47159C88D41683F87A8A833` |
| `phase18_.../remediated_findings.csv` | `0B738929A70E8A4F5A6255EE12426B1B5DC7D8D81D961585D91413342BF16C5B` |
| `phase19_.../finding_relationships.csv` | `D59651F1DA7BCC7A2D4D935EA9770392874674737848CC6D79EF792D5EFB32F3` |

These hashes are the Phase 1 immutability baseline. Any regeneration would fail Phase 1 validation.
