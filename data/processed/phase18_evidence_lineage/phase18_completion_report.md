# Phase 18 Completion Report

Generated: 2026-12-06T16:04:14.129333+00:00

## Objective

Investigate and remediate missing `source_observation_ids` on 15 Phase 17
peer-relative findings without modifying Phases 13–17 outputs.

## Answers

1. **Root cause:** After Phase 14 standalone harmonization, `provenance_for_ratio`
   queried observations with `reporting_basis=standalone`, but observations retain
   `separate` / `unconsolidated`. Lookup returned empty OID lists for all 15
   standalone peer anomalies (ILP/LUCK). Consolidated findings were unaffected.

2. **Recoverability:** All **15/15** affected findings were recoverable from
   existing observation records using `reporting_basis_original`.

3. **Complete evidence now:** **52/52** findings have complete
   source evidence in the Phase 18 merged view (remediated 15 + unchanged 37).

4. **Partially supported:** **0** findings remain partial;
   **0** remain missing.

5. **PDF pages:** Verified against original observation records
   (36/36 subject mappings) and PDF file
   existence on disk (36/36). Pages were not
   re-OCR'd from PDFs.

6. **Validation:** 12 checks; 12 passed;
   0 failed.
   - All checks passed.

7. **Phases 13–17 unchanged:** yes.

## Implementation

- Fixed `observation_lookup_bases` / `provenance_for_ratio` /
  `temporal_context_for_ratio` in `scripts/peer_anomaly/detect.py` to prefer
  `reporting_basis_original`.
- Phase 18 outputs under `data/processed/phase18_evidence_lineage/`:
  - `evidence_lineage_audit.csv`
  - `affected_findings.csv`
  - `observation_mapping.csv`
  - `evidence_completeness_report.md`
  - `validation_checks.csv`
  - `phase18_completion_report.md`
  - plus supporting `remediated_findings.csv`, `pdf_page_verification.csv`,
    `prior_phase_checksums.csv`, `evidence_completeness_detail.csv`

## Detector statistics

Remediation did **not** re-score anomalies. Observed values, peer medians,
z/modified-z/IQR flags, and anomaly decisions for the 15 findings are unchanged;
only evidence lineage fields and explanation PDF text were refreshed in the
Phase 18 copies.
