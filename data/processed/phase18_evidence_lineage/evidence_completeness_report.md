# Phase 18 — Evidence Completeness Report

Generated: 2026-12-06T16:04:14.128324+00:00

## Root cause

Phase 14 peer grouping harmonizes `separate` and `unconsolidated` to peer key
`standalone` via `annotate_ratios_for_peer_grouping`, preserving the original
label in `reporting_basis_original`.

`provenance_for_ratio` previously looked up observations with
`member["reporting_basis"]` (the harmonized `standalone` value). Observations
are indexed by their true labeling (`separate` / `unconsolidated`), so the
lookup returned no rows for standalone peer anomalies.

**Classification:** incorrect mapping between peer ratios and original
observations after basis harmonization (not missing IDs during aggregation,
not lost during statistical scoring, and not a finding-creation omission of
otherwise-resolved IDs).

Consolidated peer findings were unaffected because their basis is unchanged by
harmonization.

## Affected findings (Phase 17)

| Metric | Count |
| --- | ---: |
| Phase 17 new findings | 52 |
| Peer-relative findings | 26 |
| Peer findings missing `source_observation_ids` | 15 |
| Previously complete evidence | 37 |

## Recovery

| Status | Count |
| --- | ---: |
| Recoverable with complete OID + PDF page | 15 |
| Partial (OIDs without pages) | 0 |
| Genuinely unavailable | 0 |

All recovered observation IDs and page numbers come from existing
`experimental_observations` records. None were invented.

## Completeness after Phase 18 remediation

| Status | Count |
| --- | ---: |
| Complete evidence | 52 |
| Partial evidence | 0 |
| Missing evidence | 0 |

Phase 18 writes versioned remediated rows only. Phase 17 `new_findings.csv`
is not overwritten. The prior 37 complete findings keep identical observation
IDs.

## PDF page references

- Pages are taken from observation provenance fields (`source_pdf_page_number`).
- Subject pages matching observation records: **36/36**.
- Subject PDF files present on disk: **36/36**.
- Full re-OCR / visual re-verification of each page against the PDF bitmap was
  **not** performed in Phase 18; references are verified against the frozen
  observation store and file existence only.

## Preservation

Phases 13–17 artefact checksums before vs after this run: **identical**.
