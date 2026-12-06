# 10. Independent Calculation Validation

Hand-calculated unit tests in `scripts/cause_identification/phase3/tests/test_contribution_calculator.py`:

| Case | Result |
|---|---|
| Brief GP example (Rev +200, COS −150 → GP +50) | Pass; residual 0; % 400 / −300 |
| Both decreasing | Pass |
| Zero Δtarget → no percentages | Pass |
| Missing COS → INSUFFICIENT_DATA | Pass |
| Broken GP → NOT_RECONCILED / NOT_SUPPORTED | Pass |
| Basis mismatch rejected | Pass |
| Partial OP → no percentages | Pass |
| Unsupported OCF | Pass |

Integration: 72 priority records; Phase 1/2 hashes unchanged; only ANOMALOUS/WATCH processed.
