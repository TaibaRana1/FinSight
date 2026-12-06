# Research Limitations Disclosure Specification

**Status:** COMPLETE  
**Rule:** Every limitation below is traceable to an existing research artefact. Nothing invented.

---

## 1. Mandatory user-facing disclosure (future CCAI UI)

Display a persistent research banner (or equivalent) stating:

> Cross-Company Financial Anomaly Intelligence presents **investigative anomaly signals** from a frozen academic research corpus. Findings are **not** proof of fraud, misstatement, or regulatory violation. Precision, recall, and false-positive rates are **not** reported because no labelled fraud/non-fraud PSX dataset exists in this repository.

**Sources:** `phase19_research_evaluation/evaluation_limitations.md`; `docs/research_report/FinSight_Research_Limitations_and_Future_Work.md` §1.1, §3.

---

## 2. Structured disclosure catalogue

### D1 — Research universe limitations

| Item | Verified content | Source |
| --- | --- | --- |
| Universe size | 34-company research shell (not full PSX) | `expanded/companies.csv`; company inventory |
| Collection ≠ universe | Metadata catalogue has 20 companies | `data/metadata/companies.csv` |
| Shell issuer | ADMM retained with 0 observations / 0 PDFs; detectors blocked | `phase15_.../exclusion_decisions.csv` `EX_ADMM_SHELL` |
| Catalogue-only PDF issuer | PSO PDFs exist but not merged into analytic universe (revenue gate) | `EX_PSO_CATALOGUE_ONLY` |

**UI requirement:** Show universe = 34; never imply full-market coverage; label ADMM/PSO correctly if listed.

### D2 — Company coverage limitations

| Item | Source |
| --- | --- |
| Uneven PDF year coverage | `FinSight_Research_Limitations_and_Future_Work.md` §1.8; inventory `pdf_years` |
| Usable absolute-PKR coverage subset of shell | Phase 15/16 readiness + company dataset audit |
| Residual `unit_unknown` at ACPL/CHCC/FML/GATM deferred | `phase17_.../limitations.md` |

### D3 — Reporting-period coverage

| Item | Source |
| --- | --- |
| Missing years excluded from historical pools | Limitations §1.4 |
| Periods uneven across issuers | inventory / `historical_coverage.csv` (Phase 16) |

### D4 — Reporting-basis comparability

| Item | Source |
| --- | --- |
| Do not mix `separate` / `consolidated` / `unconsolidated` in peer cells | `data/metadata/reporting_basis_taxonomy.md`; Phase 13/14 methodology |
| Phase 14 standalone harmonization mixes separate vs unconsolidated labelling variants — false-positive risk | Phase 19 `evaluation_limitations.md` FP catalogue item 4 |
| Consolidated remains isolated from standalone peer groups | Phase 14 / Phase 17 limitations |

### D5 — Peer-group sample-size limitations

| Item | Source |
| --- | --- |
| Small peer groups (n=3–4 LOO), especially extended n=3 track | Phase 19 FP catalogue item 1; Limitations §1.2 |
| Single-method peer flags weaker support | Phase 19 (129 weaker / quality labels; Limitations cites 53 weak-support among quality rows) |
| Industry heterogeneity within cement / textile_composite | Phase 19 FP item 3 |

### D6 — Missing observations

| Item | Source |
| --- | --- |
| Missing observation must not be treated as zero | Phase 1 CCAI guardrail policy (aligned with remediation practice) |
| Cross unavailable indicators tracked | `phase13/cross_unavailable_indicators.csv` |
| ADMM zero-obs shell | `EX_ADMM_SHELL` |

### D7 — Evidence completeness

| Item | Source |
| --- | --- |
| Observation-record / file-existence checks ≠ visual PDF verification | Phase 19 evaluation_limitations; Limitations §1.6 |
| Phases 18–19 did not re-OCR pages | Limitations §1.6 |
| Phase 17 evidence completed via Phase 18 overlay (52/52) without rewriting Phase 17 CSV | Phase 18 completion / Phase 19 |

### D8 — Statistical / detector limitations

| Item | Source |
| --- | --- |
| No precision/recall/F1/accuracy/FPR | Phase 19 evaluation_limitations |
| Cross-statement thresholds are conventional heuristics | Limitations §1.3 |
| R5 is CapEx–total-assets proxy, not PPE roll-forward | Limitations §1.3; Phase 19 FP item 6 |
| Historical % changes unstable with small bases / sign changes | Limitations §1.4; Phase 19 FP item 7 |
| Severity heuristics ≠ calibrated fraud probability | Limitations §1.5 |
| Related multi-detector signals can inflate risk if naively summed | Limitations §1.5; Phase 19 relationships |

### D9 — Experimental validation limitations

| Item | Source |
| --- | --- |
| Phase 17 findings are experimental overlay only — not canonical gate rewrite | `phase17_.../limitations.md` |
| ILP/LUCK promotions require Stage B analytics; expanded file may still show unit_unknown | Phase 17 limitations |
| No auto-promotion from Phase 16 data-supported readiness | Phase 16 readiness report / design |

### D10 — Known exclusions and quarantines

| Decision | Subject | UI disclosure |
| --- | --- | --- |
| `EX_ADMM_SHELL` | ADMM | Show as excluded shell if visible |
| `EX_PSO_CATALOGUE_ONLY` | PSO | Not in analytic universe |
| `EX_LUCK_NOTE_REVENUE` | LUCK revenue misextract | Quarantine / rebind status must display |

**Source:** `phase15_dataset_remediation/stage_b/exclusion_decisions.csv`, `luck_misextraction_quarantine.csv`.

---

## 3. Future UI placement (specification only)

| Surface | Disclosure |
| --- | --- |
| `/ccai` landing | Banner D1 + global “not fraud” statement |
| Company picker | Coverage / shell / experimental badges (D1, D2, D9, D10) |
| Findings list | Corpus tag (Phase 13 / 14 / 17); peer n / method agreement where available (D5, D8) |
| Finding detail | Evidence completeness + “not visually re-verified” note (D7) |
| Peer comparison view | Basis harmonization note (D4) |
| Coverage page | Full D1–D10 structured list with artefact citations |

---

## 4. Claims that remain out of scope (must never appear in CCAI copy)

From `FinSight_Research_Limitations_and_Future_Work.md` §3:

- Proven fraud detector
- Distress predictor (e.g. Altman-style)
- Production multi-tenant risk engine claiming validated precision/recall on Pakistani fraud cases
