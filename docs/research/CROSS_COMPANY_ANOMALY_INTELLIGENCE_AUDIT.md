# Cross-Company Financial Anomaly Intelligence — Independent Audit

**Audit type:** Research and implementation audit (read-only)  
**Scope:** Cross-Company Financial Anomaly Intelligence under AI-Powered Trustworthy Financial Intelligence  
**Out of scope for modification:** All Phase 4–10 outputs, annual PDFs, Next.js/`enterprise/` fraud UI, git  
**Method:** Inspected actual scripts, CSV schemas, row counts, sample traces, and Phase 10 stored evaluation artefacts. Documentation was treated as secondary to code and data.

Companion files:
- `docs/research/CROSS_COMPANY_ANOMALY_INTELLIGENCE_DATA_INVENTORY.csv`
- `docs/research/CROSS_COMPANY_ANOMALY_INTELLIGENCE_ISSUES.csv`

---

## 1. Executive summary

Cross-Company Financial Anomaly Intelligence is a **Python research pipeline** under `scripts/` writing to `data/processed/phase6`–`phase10`. It is **not** wired into the Next.js `enterprise/` FinSight fraud/ledger UI (grep found **no** references to phase6–10 / peer_anomaly / cross_statement / psx in `enterprise/`).

**What works (verified):**
- End-to-end path from PSX PDFs → Phase 5 extractions → Phase 6 canonical tables → Phase 7 peer flags → Phase 8 cross-statement flags → Phase 9 explanations/evidence → Phase 10 robustness evaluation.
- Strict peer keys include `peer_sector` + `financial_year` + `reporting_basis` + `ratio_name` + `currency` (`scripts/peer_anomaly/comparability.py`). No evidence that Phase 7 mixes consolidated with separate/unconsolidated inside one peer group.
- Phase 8 R5/R6 match source code definitions (PPE gap; balance-sheet identity).
- Phase 9 traces observation IDs back to Phase 6 with matching values (spot traces for KOHC FY2022 and ANL FY2022).
- Phase 10 stored Jaccard / robustness figures reproduce from `phase10/*.csv` without regenerating Phase 7/8 outputs.

**What is research-worthy:**
- Transparent, reproducible unusualness detection with leave-one-out multi-method peer scoring and rule-based cross-statement checks, plus deterministic evidence-linked explanations — framed correctly as **not fraud classification**.

**What is incorrect or dangerously easy to misread:**
- `companies.csv` marks ANL `complete_fy2021_2025` while `years_with_observations=2021;2022` only (**ISSUE-003**).
- Treating “20 companies analyzed” as true for peer detection: Phase 7 primary scores **14** companies; LUCK/ILP contribute **0** available ratios; DGKC/MLCF max peer-bucket size **3** under unconsolidated/consolidated labels (**ISSUE-001/004**).

**What is incomplete:**
- R5 PPE relationship blocked; no UI; no calibrated severity; limited manual verification (15/16 spot-checks); separate vs unconsolidated taxonomy split.

**Verdict in one line:** Scientifically defensible as a **limited-sample PSX unusualness research prototype** if claims stay inside measured boundaries; **not** defensible as a production fraud detector or as a complete 20-company peer study without basis harmonization and unit fixes.

---

## 2. Actual architecture

### 2.1 Where it lives

| Layer | Path | Role |
| --- | --- | --- |
| Collection | `scripts/collect_psx_reports.py`, `data/raw/psx/`, `data/psx_collection/` | PDF intake |
| Extraction | `scripts/extract_psx_financials.py`, `scripts/psx_extraction/` | PDF → observations |
| Canonical | `scripts/prepare_phase6_canonical_datasets.py` → `data/processed/phase6/` | Analysis tables |
| Peer anomalies | `scripts/peer_anomaly/*`, `scripts/run_phase7_peer_anomaly.py` → `phase7/` | Statistical peer flags |
| Cross-statement | `scripts/cross_statement/*`, `scripts/run_phase8_cross_statement.py` → `phase8/` | Rule flags |
| Explanations | `scripts/evidence_explanations/*`, `scripts/run_phase9_explanations.py` → `phase9/` | Evidence briefs |
| Evaluation | `scripts/phase10_eval/*`, `scripts/run_phase10_evaluation.py` → `phase10/` | Robustness audits |
| Separate product | `enterprise/` Next.js | Fraud/ledger UI — **not connected** |

### 2.2 Real workflow (as implemented)

```text
PSX annual PDFs (data/raw/psx/...)
    → Phase5 extraction (financial_observations_all.csv)
    → Phase6 canonical observations + ratios + temporal
    → Phase7 peer grouping + Z / modified-Z / IQR (leave-one-out)
    → Phase8 cross-statement rules R1–R6 (same-basis YoY where needed)
    → Phase9 unify flags + retrieve Phase6 evidence + templates
    → Phase10 read-only robustness / accuracy / integrity evaluation
```

**Not present as CCAI stages:** clustering, graph anomaly, supervised ML, LLM fact generation, UI severity dashboard, fraud probability, company-size peer matching.

Phase 4 (`data/processed/phase4/`, 9 companies / 2459 obs) is an **archive**, not the live analysis set.

---

## 3. Dataset inventory (high level)

See full file list in `CROSS_COMPANY_ANOMALY_INTELLIGENCE_DATA_INVENTORY.csv`.

| Artefact | Rows (verified) | Companies | Years |
| --- | ---: | ---: | --- |
| Phase4 archive observations | 2459 | 9 | 2021–2025 |
| Phase5/6 live observations | 6209 | 19 | 2021–2025 |
| Phase6 ratios | 1064 (702 available) | 19 | 2021–2025 |
| Phase7 scored cells | 472 | 14 | 2021–2025 |
| Phase7 flags (`is_anomaly=yes`) | 144 | 14 | 2021–2025 |
| Phase8 rule rows | 600 | 17 | 2021–2025 |
| Phase8 flags | 59 | 12 | 2022–2025 |
| Phase9 unified findings | 203 | 16 | 2021–2025 |

Duplicate observation keys `(company, year, basis, metric, period)`: **0** (probe).

---

## 4. Company coverage

**Catalog:** 20 companies in `phase6/companies.csv` (10 cement, 10 textile / `peer_sector` cement or textile_composite).  
**With observations:** 19 (ADMM: 0 PDFs, 0 obs).  
**Annual PDFs on disk (Phase5 summary):** 93.  
**Phase4 vs now:** Phase4 was 9 issuers; Phase5+ expanded — Phase4 numbers are **not** current.

| Company | Ticker | Sector | PDFs | Observation years | Missing annual (catalog) | Bases seen (current) | Data quality notes |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| Attock Cement | ACPL | cement | 4 | 2022–2025 | 2021 | unconsolidated, consolidated | Partial PDF years; few available ratios |
| Artistic Denim | ADMM | textile | 0 | — | 2021–2025 | — | No local PDFs |
| Azgard Nine | ANL | textile | 5 | **2021–2022 only** | (catalog blank) | separate | PDFs FY23–25 exist but page finder failed; **status field wrongly says complete** |
| Bestway Cement | BWCL | cement | 5 | 2021–2025 | — | separate (in P7) | In P7 |
| Cherat Cement | CHCC | cement | 5 | 2021–2025 | — | separate | In P7 |
| D.G. Khan Cement | DGKC | cement | 5 | 2021–2025 | — | unconsolidated, consolidated | **Not in P7 n=4** (max peer bucket size 3) |
| Fauji Cement | FCCL | cement | 5 | 2021–2025 | — | separate | In P7 |
| Feroze1888 | FML | textile | 5 | 2021–2025 | — | (P7) | In P7 |
| Gul Ahmed | GATM | textile | 5 | 2021–2025 | — | consolidated, unconsolidated, some separate | Spot-check needed **unconsolidated**; separate often unit_unknown |
| Interloop | ILP | textile | 5 | 2021–2025 meta | — | — | **All inspected current rows unit_unknown**; 0 available ratios; not in P7 |
| Kohinoor Mills | KML | textile | 5 | 2021–2025 | — | | In P7 |
| Kohat Cement | KOHC | cement | 5 | 2021–2025 | — | separate | In P7 |
| Kohinoor Textile | KTML | textile | 5 | 2021–2025 | — | | In P7 |
| Lucky Cement | LUCK | cement | 5 | 2021–2025 | — | unconsolidated, consolidated | **0 available ratios**; not in P7 |
| Maple Leaf | MLCF | cement | 5 | 2021–2025 | — | unconsolidated, consolidated | **Not in P7 n=4** |
| Nishat Chunian | NCL | textile | 5 | 2021–2025 | — | | In P7 |
| Nishat Mills | NML | textile | 5 | 2021–2025 | — | | In P7 |
| Pioneer Cement | PIOC | cement | 5 | 2021–2025 | — | separate | In P7 |
| Power Cement | POWER | cement | 4 | 2022–2025 | 2021 | separate | In P7 |
| Sapphire Fibres | SFL | textile | 5 | 2021–2025 | — | | In P7 |

**Comparability:** Cement vs textile are separated via `peer_sector`. Within cement, **standalone label split** (separate vs unconsolidated) prevents DGKC/MLCF from joining KOHC/BWCL separate panels.

Fiscal year ends for available current rows are predominantly **30 June** (probe) — good for year alignment, but not a substitute for basis alignment.

---

## 5. Financial metric coverage

Phase6 current-period metric vocabulary (**28 names**). **No PPE / depreciation metrics exist.**

### Income statement (selected)

| Metric | Available current rows | Companies w/ available | Used in P7 ratios | Used in P8 |
| --- | ---: | ---: | --- | --- |
| revenue | 98/126 | 17 | yes | R2 |
| cost_of_sales | 93/122 | 17 | no | R3 |
| gross_profit | 98/127 | 17 | yes | no |
| operating_profit | 84/102 | 16 | yes | no |
| profit_after_tax | 91/118 | 16 | yes | R1 |
| finance_cost | 98/129 | 17 | no | R4 |

### Balance sheet (selected)

| Metric | Available | Companies | P7 | P8 |
| --- | ---: | ---: | --- | --- |
| total_assets | 91/123 | 16 | yes | R6 |
| total_liabilities | 54/58 | **9** | fallback debt | R6 |
| equity | 83/106 | 16 | yes | R6 |
| trade_receivables | 83/110 | 14 | no | R2 |
| inventory | 92/123 | 17 | quick ratio input | R3 |
| current_assets / liabilities | 91–97 | 16–17 | yes | no |
| short/long-term borrowings | 87 / 69 | 15 / 12 | debt_to_equity | R4 |
| **PPE / depreciation** | **0** | **0** | no | **R5 blocked** |

### Cash flow (selected)

| Metric | Available | Companies | P7 | P8 |
| --- | ---: | ---: | --- | --- |
| operating_cash_flow | 87/118 | 17 | yes | R1 |
| investing_cash_flow | 92/125 | 17 | no | R5 optional |
| financing_cash_flow | 88/121 | 17 | no | **not used in rules** |
| capital_expenditure | 62/78 | 10 | no | R5 required but insufficient alone |

**Units/currency:** All 6209 obs `currency=PKR`. Analysis uses `availability_status=available` absolute PKR; `unit_unknown` (715 current) excluded from absolute analysis — drives ILP/LUCK gap.

**Current vs comparative:** Nearly balanced (3109 / 3100). Primary experiments use **current only**.

**Manual verification:** Phase5 documents **15/16** targeted lookups; population-level extraction correctness **not verified**.

---

## 6. Data lineage

Example traces (verified read-only):

1. **P7** `ANOM_00003_KOHC_2022_separate_asset_turnover` → Phase9 `EXP_00001_...` → evidence `revenue` / `total_assets` observation IDs → `data/raw/psx/cement/KOHC/annual/FY2022.pdf` pages 54 / 53 → explanation cites 0.7584 vs peer median 0.46.
2. **P7** `ANOM_00008_KOHC_2022_separate_current_ratio` → current_assets / current_liabilities pages 53 / 52 on same PDF.
3. **P8** `CS_00019_ANL_2022_separate_R1` → OCF page 59, PAT page 57 on `.../ANL/annual/FY2022.pdf`.

**Caveat:** Stored page numbers are Phase5 finder outputs. This audit did **not** visually open PDFs to confirm face values on those pages.

Broken observation IDs in Phase9 evidence: Phase9 validation reported **0** missing IDs against Phase6 (prior run); this audit’s three traces all resolved.

---

## 7. Detection methodology (what FinSight actually does)

### Implemented

| Method | Implementation | Simple English |
| --- | --- | --- |
| Peer-relative Z-score | `peer_anomaly/statistics.py` `score_observation` | Flag if \|z\| ≥ 2 vs leave-one-out peers |
| Modified Z (MAD) | same; threshold 3.5 | Robust peer unusualness |
| IQR fences | Tukey 1.5×IQR | Flag outside peer fences |
| Multi-method agreement | count of methods firing | Soft severity proxy |
| Cross-statement rules R1–R4 | `cross_statement/rules.py` | Unusual YoY co-movements |
| R5 PPE | `evaluate_r5` | Always insufficient without PPE fields |
| R6 identity | `evaluate_r6` | Assets vs L+E within 0.5% or PKR 1000 |
| Deterministic explanations | Phase9 templates | No LLM facts |
| Concept-link relationships | `evidence_explanations/concepts.py` | Heuristic P7↔P8 links |

### Not implemented (for CCAI)

Clustering, graph-based CCAI, supervised ML, LLM explanation generation, financing-CF vs borrowings rule, inventory vs **revenue** decline rule (R3 uses **COS**), company-size matching, calibrated fraud scores.

### Phase7 formulas (primary)

- Peer key: `(peer_sector, FY, reporting_basis, ratio_name, PKR)`.
- Min full group size default **4**; LOO requires ≥2 peers.
- Ratios from `phase6/ratio_formulas.md` (margins, liquidity, debt/equity, turnover, OCF/PAT).
- Temporal YoY attached as **context only**, not the decision.

### How an observation becomes a Phase7 anomaly

Eligible available ratio → group with ≥4 firms → leave-one-out stats → any of Z/Mz/IQR fires → `is_anomaly=yes`. No separate severity grade beyond `method_agreement_count` and `deviation_magnitude`.

### Phase8 severity

Heuristic: medium vs high from growth/gap magnitude tiers — **not** company-size adjusted, **not** historically calibrated.

---

## 8. Peer-comparison methodology

**Grouping:** sector (`peer_sector`) + year + reporting basis + metric + PKR. **Not** by company size. Business-model nuance inside cement/textile is not modelled.

**Incomplete groups:** skipped (`comparability.py` exclusions when `n < min_group_size`).

**Why Jaccard collapses at n=5/6 (investigated, not assumed):**

Eligible available-ratio buckets by size (probe):

| Size | Buckets |
| ---: | ---: |
| 1–3 | 134 |
| 4 | 50 |
| 5 | 52 |
| 6 | **2** |

Phase10: n=4 → 104 groups / 472 cells / 144 flags; n=5 → 54 / 272 / 76; n=6 → 2 / 12 / 6.  
Jaccard n=5 = 0.528 and n=6 = 0.042 reflect **scored-universe shrinkage** (flags drop out of eligibility), not primarily threshold thrash. Threshold Jaccard at fixed n=4 remains ~0.81–0.89.

**Defensible peer policy for this dataset:** Keep **n=4 primary**; report LOO peer counts; optionally treat separate+unconsolidated as standalone **after explicit mapping**; never mix consolidated; prefer multi-method shortlist (93) for review; do not claim n=6 robustness.

---

## 9. Cross-statement methodology

| Rule | Implemented? | Metrics | Formula / trigger (code) | Missing → |
| --- | --- | --- | --- | --- |
| R1 PAT vs OCF | yes | PAT, OCF | Opposite YoY ≥20%; \|g\|≥35% escalate | insufficient |
| R2 Revenue vs receivables | yes | revenue, trade_receivables | recv growth ≥30% & gap ≥25% | insufficient |
| R3 Inventory vs COS | yes | inventory, cost_of_sales | inv growth ≥30% & gap ≥25% | insufficient |
| R4 Borrowings vs finance cost | yes | ST/LT borrowings, finance_cost | Opposite moves / large opposite | insufficient |
| R5 Capex vs PPE | **stub** | capex (+ investing) | Always insufficient: PPE absent | blocked |
| R6 BS identity | yes | assets, liabilities, equity | \|A−(L+E)\| ≤ max(1000, 0.5% scale) | insufficient |

**Not implemented among user examples:** short-term debt vs liquidity deterioration as a dedicated rule; borrowings vs **financing cash flow**; inventory vs **revenue** decline (only vs COS).

**Phase10 sensitivity (stored):** baseline 59 / permissive 79 / strict 43; Jaccard 0.75 / 0.73.  
**R6:** 46 complete identities all within tolerance.  
**Accounting soundness:** Rules are **heuristic screens**, not proofs of misstatement. Seasonality and rate regimes are not modelled.

---

## 10. Severity and explanations

- **Phase7:** no `severity` column; use multi-method count + deviation from peer median.
- **Phase8:** `severity` medium/high on threshold tiers.
- **Phase9:** templates + investigation recommendations; 203 individual findings explained; 6 combined related briefs.
- **203/203 evidence support (Phase10):** counts **individual** Phase9 explanations against retrieved evidence rows — **not** “every PDF page visually verified,” and combined briefs are audited separately for claims.
- **95.7% numerical audit:** automated match of numbers appearing in explanation text to structured P6/P7/P8 fields (with display-rounding tolerance). Measures **factual grounding of numeric tokens**, not rhetorical quality. Residuals: 67 mismatch/unverified + 51 small-integer unverifiable of 2722 checked.
- Unsupported fraud/confidence language audit: **0** issues in stored Phase10 claim audit.

---

## 11. Phase-by-phase audit

| Phase | Objective | Actual implementation | Input | Output | Validation | Status | Problems |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | Early extraction | Archived 9-co set | PDFs | `phase4/*` 2459 obs | spot-checks in archive docs | Archive | Stale if cited as current |
| 5 | Expand extract | Live 93 PDFs / 6209 obs | PDFs | `*_all.*` | 0 val errors; 15/16 spot | Complete w/ gaps | ANL OCR; units; missing items |
| 6 | Canonical | CSVs + ratios/temporal | Phase5 | `phase6/*` | quality report | Complete | Basis labels; ANL status field |
| 7 | Peer anomalies | Z/Mz/IQR LOO | Phase6 ratios | `phase7/*` | synthetic 8/8; sensitivity | Complete primary | 14/20 cos; basis split |
| 8 | Cross-statement | R1–R6 | Phase6 obs | `phase8/*` | 18/18 synth; 59/59 recalc | Complete w/ R5 gap | Heuristic; R5 blocked |
| 9 | Explanations | Deterministic + evidence | P6–P8 | `phase9/*` | 13/13; 9/9 checks | Complete | Relationship heuristic |
| 10 | Evaluation | Robustness/audits | P6–P9 read-only | `phase10/*` | stored metrics | Complete | Eval of latest stored P7–P9 |

Phase10 evaluates the **current stored** Phase7–9 artefacts (hash checks + in-memory detector re-runs matching stored flag keys per `reproducibility_results.csv`).

---

## 12. Phase 10 result interpretation

- Peer-size instability is **data/group-size scarcity**, not a broken Jaccard implementation.
- Threshold stability at n=4 is relatively strong (~0.81–0.89).
- Cross-statement flags move materially with thresholds but retain ~0.73–0.75 overlap.
- Explanation numeric grounding is strong for an automated check; still not human validation.
- Source integrity: Phase6–9 unchanged during Phase10 writes.

---

## 13. Research validity assessment

| Dimension | Assessment |
| --- | --- |
| Software correctness | Generally strong for implemented detectors; synthetic + recomputation evidence |
| Extraction correctness | Partially evidenced (15/16); mostly unverified |
| Accounting validity | Heuristic screens; R6 identity OK where complete; R5 absent |
| Statistical validity | LOO multi-method OK for small n; n=6 invalid; basis split biases peers |
| Explanation correctness | High numeric traceability; deterministic; non-fraud language |
| Real-world fraud accuracy | **Unevaluable** — no labels; do not claim P/R/F1 |

**Appropriate metrics:** Jaccard stability, method agreement, coverage, evidence trace rates, reproducibility hashes, exclusion analysis — as Phase10 already emphasizes.

---

## 14. Issue register

Full machine-readable register: `CROSS_COMPANY_ANOMALY_INTELLIGENCE_ISSUES.csv` (ISSUE-001 … ISSUE-018).

**Critical/High highlights:** basis taxonomy split; R5/PPE gap; ANL status lie; ILP/LUCK unit/ratio failure; peer-size scarcity; limited manual verification; page refs unverified visually.

---

## 15. Recommended final architecture

```text
PDFs → Extract (units+basis+PPE) → Canonical store
   → Standalone-basis mapper (documented)
   → Peer engine (sector×FY×standalone/consolidated×metric, n≥4, LOO, multi-method shortlist)
   → Cross-statement engine (R1–R4, R6; R5 when PPE present)
   → Explanation + evidence viewer (deterministic)
   → Evaluation harness (Phase10-style)
   → Optional read-only dashboard (not fraud score)
```

Incomplete inputs → explicit `insufficient_evidence`, never imputed.  
Integration with Report Trust Intelligence: shared provenance IDs only; **do not** merge into one opaque trust/fraud score.

---

## 16. Prioritized roadmap

### Stage A — Critical data corrections
1. Fix ANL `sample_status` / document FY23–25 extraction failure.  
2. Unit resolution for ILP/LUCK.  
3. Standalone basis mapping policy (separate↔unconsolidated).  
4. Extract PPE/depreciation/disposals.  
5. Expand `total_liabilities` coverage.

### Stage B — Detection methodology
1. Recompute peer panels after A (new output folder).  
2. Enable R5 when PPE present.  
3. Document severity as ordinal heuristic or redesign transparently.  
4. Keep engines independent (no merged fraud score).

### Stage C — Research validation
1. Stratified manual PDF verification of flagged findings.  
2. Retain Phase10-style sensitivity as regression suite.  
3. Supervisor/accounting review of rule heuristics.

### Stage D — Application integration
1. Read-only findings dashboard over Phase9 CSVs.  
2. Evidence viewer with PDF path/page + limitation banners.

### Stage E — FYP documentation
1. Cite Phase6/7/8/9/10 measured counts.  
2. Explicit non-fraud claims section.  
3. Dataset limitations (ADMM, ANL, basis split, R5).

---

## 17. Legitimate final research claims

**Can claim:** A reproducible PSX cement/textile research pipeline that flags peer-relative unusual ratios and cross-statement relationship screens with evidence-linked deterministic explanations; robustness characterized under peer-size and threshold changes; no fraud labels used.

**Cannot claim:** Fraud detection accuracy; complete 20-company peer analysis under primary settings; R5 PPE inconsistency detection; visual verification of all page refs; that separate and unconsolidated panels were harmonized.

---

## 18. Questions for supervisor / accounting review

1. Should Pakistani “separate” and “unconsolidated” standalone statements be mapped for peer panels?  
2. Are R1–R4 thresholds academically acceptable as investigation screens?  
3. Is n=4 LOO with MAD/IQR sufficient given sector depth?  
4. What PPE note lines should R5 require under IFRS presentation in these PDFs?  
5. How should ANL FY2023–2025 (image-heavy) be treated — OCR effort or documented exclusion?

---

## Concise verdict

| Question | Answer |
| --- | --- |
| Already working? | Pipeline P5→P10, basis-separated peers, multi-method flags, cross-statement R1–R4/R6, evidence explanations, Phase10 eval |
| Research-worthy? | Yes, as transparent unusualness research with limitations |
| Incorrect? | ANL completeness status; over-reading “20 companies” for P7; any fraud framing |
| Incomplete? | R5, UI, units for ILP/LUCK, basis harmonization, manual verification depth |
| Must fix before FYP submission? | Coverage/status honesty; basis policy decision; non-fraud claim language; optional PPE if R5 is promised |
| Safe as documented limitation? | ADMM missing; R5 blocked today; n=6 unusable; 15/16 spot-check; no fraud labels |
| Dataset sufficient for careful claims? | Yes for limited-scope claims; **no** for full 20-co peer generalisation |
| Scientifically defensible? | **Conditionally yes** if claims match measured scope |
| Next steps (priority)? | 1) Correct coverage metadata & claim language 2) Basis mapping decision 3) Unit fixes ILP/LUCK 4) PPE extract if R5 required 5) Manual verify flagged sample 6) Optional read-only demo UI |

*Audit produced without modifying Phase 4–10 research outputs or the fraud UI.*
