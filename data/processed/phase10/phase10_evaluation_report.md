# Phase 10 Evaluation Report

Generated (UTC): measured via `scripts/run_phase10_evaluation.py`

## 1. Peer-relative detection stability (Experiment A)

Primary baseline: **min peer size 4**, Z≥2.0, Modified Z≥3.5, IQR×1.5 → **14 companies, 104 groups, 472 cells, 144 flags, 93 multi-method**.

| Min peer size | Companies | Groups | Scored | Flags | Multi-method |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 17 | 116 | 508 | 158 | 106 |
| **4 (primary)** | **14** | **104** | **472** | **144** | **93** |
| 5 | 14 | 54 | 272 | 76 | 45 |
| 6 | 6 | 2 | 12 | 6 | 2 |

**Jaccard vs primary flagged set** (`company|year|basis|metric`; missing obs excluded):

| Comparison | Jaccard |
| --- | ---: |
| n=3 | 0.911 |
| n=5 | 0.528 |
| n=6 | 0.042 |
| Permissive thresholds | 0.832 |
| Strict (z2.5, IQR×2) | 0.889 |
| Very strict (z3, IQR×3) | 0.813 |

**Interpretation:** Flag identity is stable under modest threshold changes and n=3, but **highly sensitive to peer-size increases** because many cement/textile groups fall below n≥5/6. n=6 is not a usable primary setting for this dataset.

### Method agreement (baseline 144 flags)

| Pattern | Count | Share |
| --- | ---: | ---: |
| Three-method | 69 | 47.9% |
| Two-method | 24 | 16.7% |
| Modified-Z only | 37 | 25.7% |
| Z only | 8 | 5.6% |
| IQR only | 6 | 4.2% |

Multi-method shortlist (93) is more stable for review than single-method flags.

## 2. Cross-statement sensitivity (Experiment B)

Baseline flags: **59** (R1:12, R2:14, R3:20, R4:13, R5:0, R6:0).

| Config | Total flags | Jaccard vs baseline |
| --- | ---: | ---: |
| Baseline | 59 | 1.000 |
| Permissive | 79 | 0.747 |
| Strict | 43 | 0.729 |

Historical coverage: growth rules need same-basis priors; cells without priors remain insufficient. Reporting bases are never mixed in indexed current PKR buckets (integrity check passed).

**R6:** 46 complete identity checks; **all within tolerance** (no flagged breaches). Differences of zero dominate — remaining absences are missing `total_liabilities`/equity inputs, not detected imbalances.

**R5:** Blocked. Required additional fields: PPE carrying amount, depreciation/amortisation, disposals, acquisitions, accumulated depreciation. Capex alone is insufficient. No fabricated PPE used.

## 3. Explanation numerical accuracy (Experiment C1)

- Numbers checked in explanation text: **2,722**
- Exact/near matches to structured P6/P7/P8 evidence (incl. display rounding): **~95.7%**
- Unverifiable small integers (contextual): remainder category recorded in audit CSV
- Residual non-matches are primarily formatting/edge tokens, not invented magnitudes

## 4. Evidence traceability (C2)

- Individual explanations with evidence support = yes: **203/203 (100%)**
- Observation IDs resolve in Phase 6; reporting basis and year match
- PDF page presence is recorded, but **not** treated as visual page verification

## 5. Explanation completeness (C3)

For 203 individual explanations: anomaly described, values included, methods disclosed, limitations stated, and investigation-framed recommendations — **203/203** on automated completeness checks.

## 6. Relationship defensibility (C4)

- Related + potentially related pairs reviewed programmatically: **24/24** consistent with concept-map recomputation
- Judgment labels are **programmatic**, not an independent gold-standard accuracy claim
- Related pairs explicitly marked **not** independent confirmations

## 7. Unsupported claims (C5)

Pattern audit for fraud assertions, uncalibrated confidence, fraud scores, and improper independent-confirmation language: **0 issues**.

## 8. Dataset reliability (Experiment D)

| Evidence class | Finding |
| --- | --- |
| Verified accuracy | Phase 5 spot-check **15/16** (unchanged). Remaining context: GATM required `unconsolidated` vs `separate` basis filter |
| Automated consistency | 6,209 observations; 0 Phase 5 validation errors; 400 warnings (391 missing-priority) |
| Unverified extraction | Most observations lack item-level manual PDF face verification |
| Missing evidence | No PPE/depreciation metrics; total_liabilities gaps; unit_unknown rows excluded from absolute-PKR analysis |

## 9. Reproducibility and integrity (Experiment E)

| Check | Result |
| --- | --- |
| Phase 7 double in-memory re-run | pass |
| Phase 8 double in-memory re-run | pass |
| Re-run flag keys match stored Phase 7/8 | pass |
| Phase 6–9 source SHA256 unchanged during Phase 10 | yes |
| RNG | none (deterministic) |

Commands: `python scripts/run_phase10_evaluation.py` (also re-invokes Phase 7/8 detectors in memory without writing to phase7/8/).

## 10. What the FYP may legitimately claim

**May claim**

- A reproducible multi-phase pipeline for peer-relative unusualness and cross-statement relationship flags on PSX cement/textile annuals.
- Robustness/sensitivity results as measured above.
- Evidence-linked deterministic explanations with high numerical traceability and no fraud language in audited text.
- Methodological transparency (basis separation, missing-data refusals, synthetic software tests).

**Must not claim**

- Fraud detection, misconduct proof, or calibrated fraud probability.
- Real-world precision/recall/F1/ROC without independent fraud labels.
- That page references were visually verified en masse.
- That n≥6 peer analysis is supported by this sample.
- That R5 PPE inconsistency detection was performed.

## Remaining work before final demonstration/report

1. Optional extraction of PPE/depreciation/disposal lines to unlock R5.
2. Expand manual PDF spot-checks beyond 15/16 if stronger verified-accuracy claims are desired.
3. Analyst-facing packaging of Phase 9 briefs (demonstration) without merging engines into a fraud score.
4. Write FYP narrative using Phase 10 measured limitations as the scientific boundary.

---

## Phase 11A coverage clarification (dated addendum)

Phase 10 experimental metrics above (Jaccard, flag counts, explanation audits) are **unchanged**.

Coverage language for FYP reporting should follow Phase 11A:

- Catalog: **20** companies.
- Primary Phase 7 peer scoring: **14** companies (not 20).
- Complete FY2021–FY2025 **available absolute-PKR** coverage: **11** companies (see `data/processed/phase11/`).
- ANL is **not** observation-complete for FY2021–FY2025 despite legacy Phase 6 `sample_status`.

This addendum does not alter Phase 10 hashes of experimental result tables.
