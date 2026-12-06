# Phase 19 Completion Report

Generated: 2026-12-06T16:17:23.374506+00:00

## Answers

1. **Peer detector statistically defensible?**  
   **Conditionally yes** as a transparent, robust-statistic triage method (LOO median/MAD/IQR + Z),
   with documented small-sample and single-method limitations. Not a validated fraud classifier.
   Phase 14: 177 anomalies (123 multi-method).

2. **Cross-statement accounting-consistent?**  
   **Partially.** R1–R4 and R6 are mathematically coherent relationship checks with economic caveats;
   R5 is an explicit capex–assets **proxy** without PPE roll-forward. Thresholds are heuristic.

3. **Historical detector robust?**  
   **Moderately.** Abs-% floor + pooled robust stats + multi-method preference reduce tiny-change noise;
   still sensitive to base effects and one-offs. Floor sensitivity experiments are recorded.

4. **Findings evaluated:**  
   - Phase 13 anomalies: peer 144, cross 102, historical 67 (unified 313).  
   - Phase 14 peer anomalies: 177.  
   - Phase 17 experimental (Phase 18 evidence overlay): 52.  
   - Quality table rows: peer 347, cross 109, historical 86.  
   - Unique finding IDs in quality tables: 542.

5. **Complete evidence:**  
   - Phase 13 evidence audit complete: 313/313.  
   - Phase 17+18 overlay complete: 52/52.  
   - Visual PDF re-inspection: **not performed**.

6. **Related/overlapping findings:**  
   - Relationship pairs: 897.  
   - Cross-detector related pairs: 191.  
   - All originals preserved.

7. **Severity scores defensible?**  
   **As heuristics only.** Cross high/medium bands and peer/historical method-agreement labels are
   transparent but **not** calibrated predictive risk. Ground-truth ML calibration was not introduced.

8. **Experiments conducted:** 15  
   Peer Z/mod-Z/IQR threshold sweeps, outlier-peer drop, historical abs-% floors,
   method-agreement severity gate, duplicate-signal inventory.
   Details: `robustness_experiments.csv`.

9. **Limitations:** see `evaluation_limitations.md`.

10. **Ready for controlled academic demonstration?**  
    **Yes, with caveats** — evidence-linked multi-detector triage demo is supportable;
    fraud-prediction or production risk-scoring claims are **not**.

11. **Priority improvements next:**  
    1. Expert-review protocol / annotation set for a labelled evaluation subset.  
    2. Stronger peer-group design (size, homogeneity, outlier-resistant defaults).  
    3. Replace or quarantine R5 proxy until PPE components exist.  
    4. Company-year signal consolidation UI (preserve findings, present relationships).  
    5. Explicit severity schema separating statistical strength vs accounting concern vs data quality.

## Preservation

Frozen Phase 13–18 checksum match: **yes**.  
`SYS_independent_reference.json` was not modified by Phase 19.

## Validation

12 checks; 12 passed; 0 failed.
- All checks passed.

## Output directory

`data/processed/phase19_research_evaluation/`
