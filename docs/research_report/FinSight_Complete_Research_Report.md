# Cross-Company Financial Anomaly Intelligence (FinSight)

## Comprehensive Research, Dataset, Methodology and Implementation Report

**Document type:** Final Year Project technical/research documentation (as-built)  
**Repository:** https://github.com/TaibaRana1/FinSight  
**Evidence basis:** Source code under `scripts/`, `enterprise/`, Mid pipelines; recalculated statistics from `data/processed/` and `data/raw/`  
**Companion volumes:** Dataset, Methodology, Architecture, Experimental Results, Limitations (same folder)  
**Report generation context:** Post Phase 19 evaluation; research checkpoint historically associated with `eb072f6` plus local Phase 19 artefacts under `data/processed/phase19_research_evaluation/`

> **Positioning statement.** FinSight’s research contribution documented here is an **evidence-linked financial anomaly intelligence and investigation-support system** for Pakistani listed-company annual reports. It is **not** a proven fraud-prediction system and does **not** claim calibrated precision/recall.

---

## Table of contents

1. [Repository audit and component inventory](#1-repository-audit-and-component-inventory)  
2. [Research background and problem statement](#2-research-background-and-problem-statement)  
3. [Dataset description and collection](#3-dataset-description-and-collection)  
4. [Financial indicators and feature engineering](#4-financial-indicators-and-feature-engineering)  
5. [Three core detection capabilities](#5-three-core-detection-capabilities)  
6. [Evidence-grounded explanations](#6-evidence-grounded-explanations)  
7. [Experimental results Phases 13–19](#7-experimental-results-phases-1319)  
8. [Duplicate and cross-detector relationships](#8-duplicate-and-cross-detector-relationships)  
9. [Severity and risk interpretation](#9-severity-and-risk-interpretation)  
10. [System architecture and technology stack](#10-system-architecture-and-technology-stack)  
11. [User interface and functionality](#11-user-interface-and-functionality)  
12. [Testing and validation](#12-testing-and-validation)  
13. [Research contributions and novelty](#13-research-contributions-and-novelty)  
14. [Limitations and future work](#14-limitations-and-future-work)  
15. [Conclusion](#15-conclusion)  
16. [References](#16-references)

---

## 1. Repository audit and component inventory

### 1.1 Directory structure (high level)

| Path | Role |
| --- | --- |
| `scripts/` | PSX extraction, ratios, peer/cross/historical detectors, Phase 13–19 runners |
| `data/raw/` | Annual PDFs (local; large binaries gitignored) |
| `data/processed/` | Phase artefacts, observations, findings |
| `data/metadata/` | Collection metadata (partial vs research universe) |
| `enterprise/` | Next.js forensic/ledger console (separate track) |
| `app.py`, `templates/`, `static/` | Optional Flask Mid-1/Mid-2 bridge |
| `finsight_mid1part/` | Mid-1 Python package |
| `FinSight Final iteration/` | Mid-2 SYS claim-verification pipeline |
| `docs/research_report/` | This documentation pack |

### 1.2 Component inventory (summary)

Full CSV: `component_inventory.csv`. Selected rows:

| Component | Path | Status | Evidence |
| --- | --- | --- | --- |
| Peer anomaly detection | `scripts/peer_anomaly/` | Fully implemented | Phase 13/14/17 results |
| Cross-statement R1–R6 | `scripts/cross_statement/` | Fully implemented | Phase 13/17 |
| Historical YoY | `scripts/phase13/historical.py` | Fully implemented | Phase 13/17 |
| Stage B remediation | `scripts/run_phase15_*` | Fully implemented | 777 corrections |
| Evidence lineage fix | `scripts/phase18/` | Fully implemented | 15/15 recovered |
| Research evaluation | `scripts/phase19/` | Fully implemented | Phase 19 artefacts |
| Enterprise UI | `enterprise/` | Fully implemented | Separate product track |
| PSX findings UI | — | Planned/not implemented | No CCAI findings browser |
| Fraud labels | — | Planned/not implemented | Explicitly absent |
| R5 PPE roll-forward | `rules.py` R5 | Partially implemented | CapEx–assets proxy only |

### 1.3 Documentation vs code discrepancies

1. **Two (actually three) products share the FinSight name.** README presents Enterprise + Mid demos; research CCAI lives primarily as batch Python + CSV artefacts.  
2. **`data/metadata/companies.csv` lists 20 companies**; research inventory lists **34**.  
3. Enterprise marketing copy (“fraud detection”) must not be read as validated PSX fraud classification for Phase 13–19.  
4. Presence of a script does not imply UI integration (Track A findings are file-based).

---

## 2. Research background and problem statement

### 2.1 Title and summary

**Cross-Company Financial Anomaly Intelligence.** FinSight combines:

1. **Peer-relative anomaly detection** — unusual ratio levels vs industry peers in the same year and reporting-basis family.  
2. **Cross-statement inconsistency detection** — growth/identity relationships across statement faces (R1–R6).  
3. **Evidence-grounded explanations** — findings linked to observation IDs and PDF page references from source annual reports.

### 2.2 Why this problem matters

Traditional ratio dashboards and single-company trend charts rarely (a) enforce strict comparability, (b) quantify unusualness with transparent statistics, and (c) point analysts back to the exact source line and page. Distress-prediction models (e.g., Altman-style scores) optimize a different target—default/distress—often without statement-page provenance for each flag.

### 2.3 Novelty (careful claim)

FinSight’s novelty is the **integrated research implementation** of peer-relative robust statistics, cross-statement heuristics, historical pooled YoY anomalies, detector-specific readiness gates, and observation-level PDF-linked evidence—evaluated with explicit non-fraud language and Phase 19 quality audits. This report **does not** claim FinSight is the first system worldwide to compute financial ratios or peer medians.

### 2.4 What FinSight is not

- Not proof of fraud or misconduct.  
- Not a substitute for audit.  
- Not a labelled predictive model with reported F1.

Relevant methodological anchors (external literature used as background, not as FinSight evaluation scores): classical ratio analysis; robust outlier rules including modified Z-scores [1]; exploratory financial anomaly / misstatement literature as motivation for inconsistency checks [2][3]. Distinguishing FinSight from generic unsupervised ML anomaly packages: FinSight’s PSX track uses **domain-structured features and rules** with explicit evidence IDs rather than opaque embeddings alone.

---

## 3. Dataset description and collection

See also `FinSight_Dataset_Documentation.md` and `company_inventory_authoritative.csv`.

### 3.1 Sources

PSX issuer annual reports collected into `data/raw/` (127 PDFs on disk at audit time). Metadata downloads: 103 rows in `reports.csv`. Extraction via `scripts/psx_extraction/`.

### 3.2 Exact counts (recalculated)

| Statistic | Value |
| --- | ---: |
| PDFs on disk | 127 |
| Research company inventory rows | 34 |
| Companies with usable current abs-PKR obs (Stage B) | 33 |
| Stage B observation rows | 8154 |
| Usable current abs-PKR observations | 3694 |
| Distinct metrics | 28 |
| Years | 2021–2025 |
| Canonical peer / cross / hist / evidence participate | 23 / 31 / 25 / 33 |
| Phase 15 corrections / quarantines | 777 / 18 |

### 3.3 Schema and remediation

Observation fields include IDs, basis, units, analytic PKR values, and PDF paths/pages. Phase 15 fixed Unicode thousand headers for ILP/LUCK, quarantined LUCK note-reference misreads (including revenue `31.1`), and rebound verified amounts—without rewriting frozen Phase 13/14 findings.

---

## 4. Financial indicators and feature engineering

### 4.1 Extracted metrics (28)

Including: revenue, gross_profit, operating_profit, profit_after_tax, cost_of_sales, total_assets, current_assets, current_liabilities, inventory, trade_receivables, equity, total_liabilities, short/long-term borrowings, finance_cost, operating/investing/financing cash flows, capital_expenditure, cash, tax and selected expense lines (full list in Dataset Documentation).

**Not present** as Stage B standardized metrics: depreciation, PPE gross/net—blocking a true PPE roll-forward.

### 4.2 Derived ratios (8)

\[
\mathrm{GPM}=\frac{\mathrm{GP}}{\mathrm{Rev}},\ 
\mathrm{OPM}=\frac{\mathrm{OP}}{\mathrm{Rev}},\ 
\mathrm{NPM}=\frac{\mathrm{PAT}}{\mathrm{Rev}}
\]

\[
\mathrm{CR}=\frac{\mathrm{CA}}{\mathrm{CL}},\ 
\mathrm{QR}=\frac{\mathrm{CA}-\mathrm{Inv}}{\mathrm{CL}}
\]

\[
\mathrm{D/E}=\frac{\mathrm{Debt}}{\mathrm{Equity}},\ 
\mathrm{AT}=\frac{\mathrm{Rev}}{\mathrm{TA}},\ 
\mathrm{OCF/PAT}=\frac{\mathrm{OCF}}{\mathrm{PAT}}
\]

Debt prefers interest-bearing borrowings; may fall back to total liabilities (implemented special case). Missing inputs → unavailable calculation (no silent fabrication).

Temporal YoY percent changes feed historical detection and several cross rules.

---

## 5. Three core detection capabilities

Detailed equations and rule tables: `FinSight_Methodology_and_Algorithms.md`.

### 5.1 Peer-relative

- Group by industry × year × basis family × ratio × PKR.  
- Leave-one-out robust stats; flags at \(|Z|\ge 2\), \(|M|\ge 3.5\), IQR fences \(1.5\times\).  
- Primary \(n\ge 4\); extended \(n=3\) requires multi-method agreement.  
- Phase 17 separately promotes ILP/LUCK experimentally without rewriting canonical gates.  
- Worked example: KOHC 2022 separate asset turnover (Section in Methodology).

### 5.2 Cross-statement (R1–R6)

Implemented rules only—no hypothetical extras. R5 documented as **CapEx vs total-assets growth proxy**.

### 5.3 Historical YoY

Pooled sector×metric×basis percent changes; abs floor 20%; robust flags; no year imputation.

---

## 6. Evidence-grounded explanations

Journey: PDF → observation_id → normalized metric → detector → finding → supporting OIDs → page refs → template explanation.

**Phase 18:** After Phase 14 standalone harmonization, provenance incorrectly queried `reporting_basis=standalone`. Fix: prefer `reporting_basis_original`. Result: **15/15** recovered; **52/52** Phase 17 findings complete in merged evidence view. Observation-record verification ≠ visual PDF inspection.

---

## 7. Experimental results (Phases 13–19)

| Phase | Headline results |
| --- | --- |
| 13 | 313 unified findings (144 peer, 102 cross, 67 hist); 717 evidence rows |
| 14 | 177 peer anomalies; peer gate 23 |
| 15 | 777 corrections; 18 quarantines; gates frozen |
| 16 | ILP/LUCK data-supported; no auto-promote |
| 17 | 52 experimental findings (26/7/19); 37/52 evidence then |
| 18 | 15 recovered; 52/52 evidence; 12/12 checks |
| 19 | Quality audits; 897 relationship pairs; 15 experiments; demo-ready with caveats |

**Do not sum 313+177+52.** Details: `FinSight_Experimental_Results.md`.

---

## 8. Duplicate and cross-detector relationships

Phase 19 builds pairs by company-year using shared observation IDs, shared metrics, and related metric families. **897** pairs; **191** cross-detector related. Findings are **preserved** (not merged) so investigators can see complementary signals without silently deleting evidence.

---

## 9. Severity and risk interpretation

| Detector | “Severity” mechanism | Meaning |
| --- | --- | --- |
| Cross | high/medium/none bands | Heuristic threshold intensity |
| Peer / hist (unified) | multi_method vs single_or_unspecified | Method agreement proxy |

Distinguish carefully:

1. Statistical anomaly strength  
2. Accounting concern (needs expert judgment)  
3. Data quality  
4. Financial risk  
5. Fraud probability ← **not estimated**

---

## 10. System architecture and technology stack

Three tracks (Research Python CCAI; Enterprise Next.js; Mid Flask/SYS). Mermaid diagrams and API notes: `FinSight_System_Architecture.md`.

Research stack: Python batch → CSV artefacts.  
Enterprise: Next.js, Prisma, ledger APIs.  
No verified wiring from Enterprise UI to Phase 13–19 finding stores.

---

## 11. User interface and functionality

| Interface | Status | CCAI Phase findings |
| --- | --- | --- |
| Enterprise tabs (Overview, Claims, Agents, Ratios, Smart Audit, …) | Fully functional as forensic/ledger demo | Not integrated |
| Flask Mid-1/Mid-2 | Optional demo | SYS Mid-2 track |
| Dedicated PSX anomaly investigator UI | Not implemented | Use CSV/artefacts |

Screenshots: not fabricated; capture locally if needed for FYP appendix.

---

## 12. Testing and validation

| Test / check | Purpose | Result | Phase |
| --- | --- | --- | --- |
| `scripts/phase13/test_phase13.py` | Canonical phase invariants | Used in pipeline | 13 |
| `scripts/phase14/test_phase14.py` | Harmonization / n3 rules | Pass when artefacts present | 14 |
| `scripts/phase15/test_*.py` | Unicode unit + Stage B | Pass | 15 |
| Phase 15 verification SAFE | Independent remediation audit | SAFE | 15 |
| Phase 16 validation | Readiness reassessment | 21/21 in summary | 16 |
| Phase 17 validation | Experimental overlay | 21 checks reported in phase docs | 17 |
| `scripts/phase18/test_phase18.py` | Lineage recovery | 8/8 | 18 |
| `scripts/phase19/test_phase19.py` | Evaluation artefacts | 6/6 | 19 |
| Enterprise `npm run test:ci` | UI/engines | Separate track | Enterprise |
| Frozen hash checks | Phases unchanged by later runs | Verified in 18/19 | 18–19 |

---

## 13. Research contributions and novelty

| Contribution | Implemented? | Support | Unverified |
| --- | --- | --- | --- |
| Multi-company PSX anomaly intelligence | Yes | Phases 13–17 | Predictive fraud validity |
| Peer-relative robust LOO detection | Yes | Code + results | Economic materiality |
| Cross-statement R1–R6 | Yes | Rules module | R5 accounting completeness |
| Historical pooled YoY | Yes | historical.py | Event labelling |
| Observation-level PDF lineage | Yes | Evidence tables; Phase 18 | Visual page audit |
| Reporting-basis-aware peers | Yes | Phase 14/18 | Perfect label equivalence |
| Detector-specific readiness | Yes | 12B/16/17 | Exhaustive sector coverage |
| Cross-detector relationships | Yes | Phase 19 | Causal event model |
| Research-quality evaluation | Yes | Phase 19 | Labelled metrics |

---

## 14. Limitations and future work

See `FinSight_Research_Limitations_and_Future_Work.md`. Headline: no fraud labels; small peers; heuristic thresholds; R5 proxy; UI gap for research artefacts; no visual PDF re-inspection in Phases 18–19.

---

## 15. Conclusion

FinSight’s Cross-Company Financial Anomaly Intelligence track implements a reproducible pipeline from Pakistani annual-report PDFs through normalized observations, eight derived ratios, and three complementary detectors—peer-relative robust statistics, cross-statement relationship rules, and historical YoY pooled anomalies—each gated by explicit eligibility logic and linked, where complete, to observation IDs and PDF page references. Phase 15 remediated critical unit and LUCK note-reference errors; Phase 17 experimentally extended ILP/LUCK; Phase 18 restored peer evidence lineage after basis harmonization; Phase 19 audited detection quality without inventing fraud labels.

The system can support a **controlled academic demonstration** of transparent, evidence-linked anomaly **triage**. It cannot yet support claims of validated fraud detection performance. That boundary is a feature of scientific honesty, not a documentation omission.

---

## 16. References

Only works used as methodological background (no fabricated DOIs):

1. Iglewicz, B., & Hoaglin, D. C. (1993). *How to Detect and Handle Outliers*. ASQC Quality Press. (Modified Z-score practice; constant 0.6745 used in code.)  
2. Beneish, M. D. (1999). The detection of earnings manipulation. *Financial Analysts Journal*, 55(5), 24–36. (Motivation for quantitative misstatement screens; **FinSight does not implement the Beneish M-score as a detector**.)  
3. Altman, E. I. (1968). Financial ratios, discriminant analysis and the prediction of corporate bankruptcy. *Journal of Finance*, 23(4), 589–609. (Classic distress prediction contrast; **not FinSight’s objective function**.)  
4. Penman, S. H. *Financial Statement Analysis and Security Valuation* (textbook tradition). (Background on ratio interpretation and statement articulation.)  

Project primary sources: repository paths listed in `FinSight_Research_Report_Source_Inventory.csv`.
