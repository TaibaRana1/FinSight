# 5. Evidence Traceability Methodology

Every explanation links to supporting records via stable IDs:

| Prefix | Source |
|---|---|
| `AID::` | Phase 2 anomaly (synthesized stable key) |
| `CHG::` | Phase 1 change |
| Stage B observation IDs | Original Stage B / Phase 1 observation refs |
| `P3::` / `P3C::` | Phase 3 analysis / component |
| `P4::` | Phase 4 relationship year evaluation |
| `EXP::` | Phase 5 explanation |
| `CONF::` | Contradiction case |

`explanation_evidence.csv` stores one row per linked evidence item with `evidence_source`, `evidence_type`, and company/year/basis/metric for contamination checks.

Claims without evidence are only allowed for the explicit `MISSING_EVIDENCE` classification.
