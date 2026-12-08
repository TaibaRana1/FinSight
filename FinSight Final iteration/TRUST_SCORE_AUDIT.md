# Report Trust Score: platform-wide audit (2026-12-08)

Scope: every generated Mid-2 company-year report on disk (85 reports, 27 companies,
FY2021–FY2025, all `multi_agent_deterministic`; LLM-generated reports use the same artefacts
and the same scoring path). SYS FY2025 was only the starting example; nothing below is
SYS-specific. No evidence, verification record, PDF or Stage B file was changed.

## 1. Where a "trust" number is produced and shown

| Component | What it computes | Shown as | Status |
|---|---|---|---|
| `mid2_web._trust` (used by `load_bundle` and `apply_verification`) | Report Trust Score (coverage-adjusted, independence-weighted) | Mid-2 dashboard trust panel, visual report ring (`static/mid2_report.js`) | **Fixed** (see §3) |
| `mid2_web._summary_from_verification` | Claim support rate = supported / claims | Dashboard "Reference claim support", "Generation claim support" | Fixed: 0 claims gave 0% instead of "not computed"; now also exposed as `claim_support_pct` with `score_kind` |
| `mid2_actions._ui_rows_from_verification` | Claim support rate | Uploaded-report audit | Same `or 1` bug fixed |
| `external_audit/pipeline.py` | Claim support rate | "Claim support rate" card | Correct; status line said "trust", now "claim support" |
| `finsight_mid1part` / `trust_score.py` | Mid-1 claim support rate / legacy POC weighted score | Mid-1 page, labelled "Claim support rate" | Separate product, correctly labelled, unchanged |
| `scripts/platform_kernel/adapters/mid2_sys_trust.py` | Dossier `claim_support_rate` findings (explicitly "not the legacy POC weighted trust score") | Dossier Financial Trust Report | Correctly labelled; under active edit by its owner, unchanged |
| `enterprise/` | Fraud-risk scores | Enterprise UI | Not a report trust score; unchanged |

## 2. Findings (before the fix)

1. **Labels overclaimed.** "Fully supported by available evidence" only checked for contradicted
   or unverifiable claims and missing checks. It ignored (a) claims supported only by the same
   extracted data (never confirmed by the PDF) and (b) unexplained disagreement with independent
   publishers. Example: FML FY2025 — 0 of 17 claims confirmed by the PDF — was "Fully supported".
   FCCL FY2023/FY2024, ILP FY2023 and PIOC FY2022 were "Fully supported" while 3 report figures
   disagreed with SBP/PSX without explanation.
2. **The report banner said "Every figure matches the cited evidence"** whenever no claim was
   contradicted or unverifiable and no check was skipped — including FML FY2025 and the four
   reports above. It also said "N of M figures … were matched to the company's own annual report"
   using the Supported count, which includes same-source-only claims.
3. **Two different numbers were both treated as "trust".** The banner fell back to the claim
   support rate (`summary.trust_score`, usually 100%) when the Trust Score was missing, and to 0%
   when both were missing.
4. **Score not exactly reproducible.** The score multiplied by the *rounded* coverage percentage
   (e.g. 15/16 = 93.75% used as 93.8%). PIOC FY2023 showed 74.4 where the exact value is 74.3.
5. **No claims → 0%.** `_summary_from_verification` and `mid2_actions` divided by `total or 1`.
6. A test asserting the same-source caveat says limited-independence checks are "not that the
   data matches the annual report" was failing after the caveat was rewritten.

## 3. Methodology: existing vs corrected

The numeric formula is unchanged (it was already documented and is applied identically to every
company, period and generation mode):

    Trust = (PDF-confirmed claims x 1.0 + same-source-only claims x 0.5) / claims
            x (available required figure slots / 16)
            x (1 - 0.5 x unexplained independent mismatches / independent figures compared)

Corrections:

| Aspect | Before | After |
|---|---|---|
| Coverage term | rounded `coverage_pct / 100` | exact `available / slots`; rounded once at the end |
| Reproducibility | inputs partly hidden | `components` (every count) and `calculation` (the arithmetic, e.g. `(12 x 1.0 + 5 x 0.5) / 17 claims x 16/16 required figures x (1 - 0.5 x 3/18) x 100 = 78.2`) |
| Separation | one score + mixed label | `dimensions.evidence_coverage`, `dimensions.primary_source` (PDF re-read; not an independent publisher), `dimensions.independent_source` (SBP FSA / PSX) |
| Label order | Contradictions → Partial → Fully | No claims → Contradictions → **Independent sources disagree** → **Same extracted data only** → Partial (incl. any same-source-only claim) → Fully |
| "Fully supported" requires | no contradicted/unverifiable, all checks run, no missing figures | additionally: **every claim confirmed by the PDF** and **no unexplained independent mismatch** |
| Banner sentence | built in JS, "Every figure matches…" | server `headline` built from the records (claims are never called "figures"); JS fallback never overclaims |
| Missing score | fell back to claim support or 0% | shown as "—" |

## 4. Affected reports (label or score changed by the fix)

23 labels corrected; 1 score changed by 0.1 (exact coverage arithmetic). GATM FY2025 also
changed (25.0 → 30.0) during the audit, but only because its records were regenerated.

| Report | Score | Label before | Label after |
|---|---|---|---|
| ANL FY2022 | 70.3 | Partially supported | Independent sources disagree on some figures |
| BWCL FY2023 | 43.8 | Partially supported | Supported by the same extracted data only (not confirmed by the PDF) |
| BWCL FY2024 | 45.5 | Partially supported | Independent sources disagree on some figures |
| DGKC FY2022, FY2023, FY2025 | 85.3 | Fully supported, with derived inputs | Partially supported (5 claims same-source only) |
| FCCL FY2023 | 78.2 | Fully supported, with derived inputs | Independent sources disagree on some figures |
| FCCL FY2024 | 86.3 | Fully supported, with derived inputs | Independent sources disagree on some figures |
| FCCL FY2025 | 94.1 | Fully supported, with derived inputs | Partially supported (2 same-source only) |
| FML FY2025 | 50.0 | Fully supported, with derived inputs | Supported by the same extracted data only (not confirmed by the PDF) |
| HCAR FY2024 | 85.3 | Fully supported, with derived inputs | Partially supported |
| ILP FY2021 | 75.8 | Partially supported | Independent sources disagree on some figures |
| ILP FY2023 | 86.3 | Fully supported, with derived inputs | Independent sources disagree on some figures |
| KAPCO FY2022 | 70.6 | Partially supported | Independent sources disagree on some figures |
| KAPCO FY2023 | 85.3 | Fully supported, with derived inputs | Partially supported |
| KOHC FY2021 | 88.9 | Partially supported | Independent sources disagree on some figures |
| KOHC FY2022, FY2023, FY2025 | 94.1 | Fully supported, with derived inputs | Partially supported |
| PIOC FY2022 | 86.3 | Fully supported | Independent sources disagree on some figures |
| PIOC FY2023 | 74.4 → 74.3 | Partially supported | Independent sources disagree on some figures |
| PIOC FY2024 | 68.8 | Partially supported | Independent sources disagree on some figures |
| SYS FY2025 | 94.1 | Fully supported, with derived inputs | Partially supported (2 same-source only) |

After the fix, across all 85 reports: 44 Partially supported, 17 Fully supported (every claim
PDF-confirmed, full coverage, all checks run, no disagreement), 11 Independent sources disagree,
9 Contradictions found, 2 Same extracted data only, 2 Fully supported with derived inputs.
Every score recomputes exactly from its `components`.

## 5. Tests

`tests/test_trust_score_consistency.py`:
- formula and labels with synthetic records: full PDF confirmation, missing evidence, same-source
  only, mixed PDF/same-source, contradictions, unverifiable claims, independent verification,
  unexplained and explained mismatches, not-comparable rows, no claims, single period, exact
  coverage arithmetic, separate dimensions, no generation-mode input, claim-support labelling;
- presentation: the banner never says "Every figure/claim matches" and never falls back to the
  claim support rate or 0%;
- regression over every generated report: score recomputed from components, calculation string
  ends with the score, claim counts add up, "Fully supported" only when the records allow it,
  headline mentions same-source-only claims and independent disagreement when present, same rule
  for every generation mode.

## 6. Limitations

- All reports on disk are deterministic; the LLM path is covered by construction (scoring reads
  only verification records) and by the no-mode-input test, not by a stored LLM report.
- Scores themselves are unchanged except PIOC FY2023 (-0.1); the weights (1.0 / 0.5 / 0.5) remain
  a documented policy choice, not a validated calibration.
- The dossier adapter reports claim support rates, not this Trust Score; aligning the dossier
  with the Mid-2 Trust Score is a separate change to a module under active edit.
