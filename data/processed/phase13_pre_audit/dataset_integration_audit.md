# Dataset & Canonical Readiness Integration Audit

**Audit type:** Inspection only (no dataset or readiness modifications)  
**Authoritative readiness file:** `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`  
**Generated for:** Phase 13 pre-implementation

---

## 1. Canonical file schema and counts (verified)

Columns present:

- `company_id`, `industry`, `overall_readiness`
- `peer_relative_readiness`, `cross_statement_readiness`, `historical_readiness`, `evidence_explanation_readiness`
- `participate_peer_relative`, `participate_cross_statement`, `participate_historical`, `participate_evidence_explanations`
- `historical_consecutive_usable_years`, `cross_statement_testable_pairs`, `methodology`

Verified counts (34 companies):

| Metric | Value |
| --- | ---: |
| Overall Ready | 18 |
| Overall Partially Ready | 13 |
| Overall Not Ready | 3 |
| Peer participate | 23 |
| Cross participate | 31 |
| Historical participate | 25 |
| Evidence participate | 33 |

`methodology=phase12b_reconciliation_canonical_v1` on all rows.

---

## 2. Downstream consumption — critical finding

**No Phase 7 / 8 / 9 / 10 detection or explanation runner reads `canonical_capability_readiness.csv`.**

Repo-wide consumers of the path are limited to:

- `scripts/reconcile_phase12b_readiness.py` (writer)
- Markdown under `data/processed/phase12b_reconciliation/`

Phase 7 hard-codes input:

```text
data/processed/phase6/financial_ratios.csv
data/processed/phase6/financial_observations.csv
```

Phase 8 hard-codes:

```text
data/processed/phase6/financial_observations.csv
```

Phase 9 loads Phase 6 + Phase 7/8 outputs only.

**Consequence:** Canonical classifications are **not respected at runtime**. Detection still runs on the locked Phase 6 baseline (~20 companies / 6209 observations), not the expanded panel (34 / 8136).

---

## 3. Dataset compatibility layers

| Layer | Companies | Observations | Used by current detectors? |
| --- | ---: | ---: | --- |
| Phase 4 archive | 9 | 2459 | No (archive) |
| Phase 6 canonical | 20 | 6209 | **Yes (P7/P8/P9)** |
| Expanded (12A) | 34 | 8136 | Readiness audits only |
| Canonical readiness | 34 | n/a (labels) | **Not consumed** |

Compatibility rules that **are** enforced inside Phase 7/8 on Phase 6 data:

- Currency PKR
- Current-period designation
- Reporting basis not mixed inside a peer group / YoY pair
- Missing values skipped (no imputation)
- Comparative observations excluded from usable index in readiness/detection helpers that filter `period_designation=current`

Compatibility rules defined in readiness but **not** enforced by detectors:

- `participate_*` gates
- Expanded industry peer pools beyond cement/textile_composite
- Canonical CROSS_PAIRS catalog (8 pairs) vs Phase 8 rule set
- Historical consecutive-year participation for a historical detector (detector absent)

---

## 4. Company eligibility vs current detectors

### Peer-relative

Canonical `participate_peer_relative=yes` (23) includes expansion and Phase 6 companies. Phase 7 actually scored:

`ANL, BWCL, CHCC, FCCL, FML, GATM, KML, KOHC, KTML, NCL, NML, PIOC, POWER, SFL` (**14**).

Canonical peer-yes companies **absent from Phase 7 scored set** include:  
`ACPL, ATRL, DGKC, EFERT, FATIMA, FFC, MLCF, NRL, PRL` (and other expansion peers depending on grouping).

Intersection of Phase 7 scored companies with canonical `participate_peer_relative=no`: **empty** (Phase 7 subset happens to avoid peer-no names, but this is coincidence of Phase 6 cement/textile coverage — not gate enforcement).

### Cross-statement

Canonical participate = 31. Phase 8 evaluated 17 Phase 6 companies. No gate against `participate_cross_statement=no`.

### Historical

Canonical participate = 25. **No historical anomaly results artifact exists.**

### Evidence

Canonical participate = 33; only ADMM blocked. Phase 9 evidence is generated for Phase 7/8 findings only (Phase 6 provenance). ILP/LUCK can be evidence-ready while analytic Not Ready — consistent with freeze docs, unused by Phase 9 for those firms because they produce no P7/P8 findings.

---

## 5. KAPCO / NRL / SEARL (canonical treatment)

| Company | Overall | Peer class | Peer part. | Cross | Hist | Evid | Required Phase 13 treatment |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **KAPCO** | Partially Ready | Excluded | **no** | Ready / yes | Ready / yes | Ready / yes | Allow cross + historical + evidence; **forbid peer-relative detection claims** |
| **NRL** | Ready | Partially Ready | **yes** | Ready / yes (6 pairs) | Ready / yes | Ready / yes | Eligible for all four capabilities under canonical rules |
| **SEARL** | Partially Ready | Excluded | **no** | Ready / yes | Ready / yes | Ready / yes | Same as KAPCO: no peer-relative participation |

**Current detector treatment:** None of KAPCO/NRL/SEARL appear in Phase 7 scored company list (they are outside the Phase 6 cement/textile peer panels used). They are therefore neither correctly gated nor incorrectly scored today — **Unverified for expanded-data detection** until Phase 13 wires expanded inputs + canonical gates.

---

## 6. Not Ready companies

| Company | Overall | Notes |
| --- | --- | --- |
| ADMM | Not Ready | No annual PDFs; all capabilities blocked including evidence |
| ILP | Not Ready | `unit_unknown`; evidence Ready only |
| LUCK | Not Ready | `unit_unknown`; evidence Ready only |

Phase 7 correctly has no available ratios for ILP/LUCK in Phase 6 path (unit blockers). Must remain excluded from analytic peer/cross/hist detection on expanded data unless units are fixed (out of Phase 13 detection scope unless separately remediated).

---

## 7. Partially Ready handling

Canonical Partially Ready overall companies retain **capability-specific** flags. Correct Phase 13 behavior is per-flag, not overall-label:

- Example: `HCAR` overall Partial, peer Excluded (`participate_peer=no`) but cross/hist/evid can participate.
- Example: `GATM` overall Ready but `participate_historical=no` (only 1 consecutive usable year) — historical detection must skip even if overall Ready.

**Current code does not implement this branching.**

---

## 8. Missing data, duplicates, comparative rows

| Concern | Finding |
| --- | --- |
| Imputation | Not used in P7/P8/P9 or readiness usable indexes (skip) — **correct** |
| Comparative periods | Filtered via `period_designation=current` in detection usable indexes — **correct pattern** |
| Duplicate / conflicting obs | Extraction/readiness prefer higher `extraction_confidence` when collapsing; residual duplicate risk **Unverified** exhaustively on expanded 8136 rows |
| Fabricated values | No evidence of fabricated analysis values in research pipeline; Enterprise/POC use synthetic/fictional data in **separate** stacks |

---

## 9. Outdated readiness files

Still present and easy to misuse:

- `data/processed/expanded_readiness/*` (Audit A — 20 Ready overall)
- `data/processed/phase12b/*` (Audit B — 17 Ready overall)
- `data/processed/dataset_readiness/*` (earlier baseline audit)

**Authoritative for Phase 13:** only `phase12b_reconciliation/canonical_capability_readiness.csv`.

---

## 10. Verdict

Canonical readiness is **correctly frozen as a table** and **incorrectly integrated (i.e., not integrated)** into detection engines. Dataset expansion to 34 companies is **complete as data**, but detection still runs on Phase 6. Phase 13 must wire expanded observations/ratios **and** enforce canonical participation flags before claiming multi-industry CCAI results.
