# Evidence Traceability

Every interpretation includes `supporting_evidence_ids` referencing:

- Phase 5 `explanation_id`
- Phase 2 `anomaly_id`
- Phase 1 `change_id` (when present)
- Phase 3 analysis / component IDs (when present)
- Phase 4 relationship result IDs (when present)
- Stage B observation IDs from Phase 5

Validation requires non-empty evidence IDs on all rows. Associations are annotated as context only; partial bridges remain explicitly partial; conflicts are retained in limitations.
