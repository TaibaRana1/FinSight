# Phase 19 — Architecture and Evaluation-Readiness Audit

Checkpoint: `eb072f6` (GitHub `TaibaRana1/FinSight`).  
Scope: read-only inspection of detection, evidence, and Phase 13–18 artefacts.  
This document does **not** assert that passing unit tests imply scientific correctness.

## 1. System architecture (detection stack)

```
Observations (Phase 5/15 Stage B)
        │
        ▼
Ratios + temporal metrics (Phase 6 / Phase 13 derive)
        │
        ├─► Peer-relative detector (`scripts/peer_anomaly`)
        │     • Group key: peer_sector × FY × reporting_basis × ratio × PKR
        │     • Phase 14: separate|unconsolidated → standalone for grouping only
        │     • Stats: leave-one-out mean/median/stdev/MAD/IQR
        │     • Flags: |Z|≥2, |modified-Z|≥3.5, IQR fences 1.5×
        │     • Provenance: RATIO_INPUT_METRICS → observation IDs (Phase 18 fix)
        │
        ├─► Cross-statement detector (`scripts/cross_statement`)
        │     • Rules R1–R6 (growth gaps / identity / capex–assets proxy)
        │     • Severity: none|medium|high heuristic thresholds
        │
        └─► Historical YoY detector (`scripts/phase13/historical.py`)
              • Pool YoY % changes by sector×metric×basis
              • |%Δ|≥20% floor + Z/mod-Z/IQR; prefer multi-method agreement
```

Eligibility gates (Phase 12B/13/14/16/17) control which companies enter each detector.
Experimental Phase 17 overlays ILP/LUCK without rewriting canonical gates.

## 2. Component readiness for research evaluation

| Component | Artefacts | Eval-ready? | Caveats |
| --- | --- | --- | --- |
| Peer detector | Phase 13/14/17 results | Yes | Small n; single-method flags; cement/textile focus |
| Cross-statement | Phase 13/17 | Yes | Threshold heuristics; R5 is proxy without PPE |
| Historical | Phase 13/17 | Yes | %Δ unstable near zero; industry pools still small |
| Evidence lineage | Phase 13 evidence + Phase 18 remediation | Yes for experimental merged view | Visual PDF re-inspection not done in Phase 18/19 |
| Severity | Labels on cross + method-agreement proxies | Partial | **Not** calibrated fraud risk |
| Ground-truth fraud labels | None | **No** | Do not report precision/recall/F1 |

## 3. Statistical design notes (peer)

- Minimum full group size: 4 (primary); extended n=3 requires ≥2 method agreement.
- Leave-one-out peers can be 2–3 → high false-positive risk explicitly noted in status fields.
- Median/MAD/IQR are appropriate robust choices for small samples; classic Z is outlier-sensitive.
- Extreme peers can distort mean/stdev and IQR fences; Phase 19 tests this via drop-extreme experiment.
- Currency constrained to PKR; period to `current`.

## 4. Accounting design notes (cross)

- R1–R4: economically interpretable but threshold cutoffs (20%/30%/35%/40%) are conventional.
- R5: explicitly **not** a PPE roll-forward; PPE/depreciation/disposals unavailable.
- R6: identity check; residuals may be rounding or incomplete mapping.
- Status vocabulary separates `potential_inconsistency` vs `detected_inconsistency` vs insufficient evidence.

## 5. Historical design notes

- Consecutive-year requirement; missing years excluded (no imputation).
- Absolute 20% floor reduces tiny-change flags.
- Still cannot separate one-off events from structural shifts without narrative context.

## 6. Severity / risk scoring

- Cross: high/medium from rule magnitude bands.
- Peer/historical unified explanations: `multi_method` vs `single_or_unspecified` (agreement count), not a numeric risk score.
- **No ground-truth calibration.** Treat as heuristic triage aids only.

## 7. Evidence / explanations

- Phase 13: 717 evidence rows with PDF pages recorded for explained findings.
- Phase 18: recovered observation IDs for 15 standalone peer findings after basis-harmonization bug.
- Explanations are template-based (deterministic); accuracy depends on provenance completeness.

## 8. Evaluation constraints adopted for Phase 19

1. No fabricated fraud labels or invented precision/recall.
2. Frozen Phase 13–18 paths are checksum-verified, not rewritten.
3. Robustness experiments use in-memory copies / stored LOO stats only.
4. Anomaly ≠ fraud; language in outputs forbids automatic misstatement claims.

## 9. Evaluation corpora

1. **Canonical Phase 13** unified findings (313) + detector detail tables.
2. **Canonical Phase 14** peer anomalies (177 `is_anomaly=yes`).
3. **Experimental Phase 17** findings (52) with Phase 18 remediated evidence overlay for the 15 previously incomplete peer rows.
