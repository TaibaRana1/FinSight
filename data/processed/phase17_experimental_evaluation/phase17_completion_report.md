# Phase 17 — Completion Report

**Generated:** Phase 17A gate review + Phase 17B experimental evaluation  
**Output root:** `data/processed/phase17_experimental_evaluation/`

## Three-layer distinction

| Layer | Result |
|---|---|
| **Data availability** | ILP/LUCK have Stage B usable absolute-PKR series (FY2021–2025) |
| **Formally promoted eligibility** | 6 company–detector gates `PROMOTE` (peer, cross, historical × ILP & LUCK). Evidence already frozen-eligible → `DO_NOT_PROMOTE` (no additional promotion) |
| **Experimental findings** | 52 new findings for promoted companies only (Phase 17 directory). Frozen Phase 13/14 **unchanged** |

Usable data ≠ automatic eligibility. Eligibility ≠ automatic findings.

---

## 1–2. Gate outcomes

| Company | Peer-relative | Cross-statement | Historical | Evidence |
|---|---|---|---|---|
| **ILP** | **PROMOTE** | **PROMOTE** | **PROMOTE** | DO_NOT_PROMOTE (already frozen yes) |
| **LUCK** | **PROMOTE** | **PROMOTE** | **PROMOTE** | DO_NOT_PROMOTE (already frozen yes) |

### Why promoted (existing rules only)

- **Peer:** Ready under Phase 12B/14 rules on Stage B — textile/cement primary n≥4 harmonized cells; quarantines excluded; LUCK safeguards passed.
- **Cross:** Ready — ILP 35 / LUCK 34 same-year/basis Audit A testable pairs.
- **Historical:** Ready — 5 consecutive usable absolute-PKR years each.
- **Evidence:** Already `participate_evidence_explanations=yes` in canonical freeze.

### LUCK safeguards (all passed)

- 18 quarantines remain excluded; 4× revenue `31.1` never analytic; rebinds only with PDF evidence; consol vs standalone separated; frozen expanded does not mark `31.1` available.

### ILP safeguards

- 310 unit corrections independently VERIFIED; thousand-PKR normalization confirmed; FY2021–2025 coverage verified by metric/basis in gate artefacts.

---

## 3–5. Counts

| Metric | Value |
|---|---:|
| Newly promoted company–detector combinations | **6** |
| Phase 17B executed | **Yes** |
| New findings (promoted companies) | **52** |
| With complete observation/PDF evidence | **37** |
| Incomplete evidence (ratio rows lacking `source_observation_ids`) | **15** |
| Validation fails | **0** |

Findings by detector: peer 26 · cross 7 · historical 19  
Findings by company: LUCK 34 · ILP 18

The 15 incomplete-evidence peer findings are an **existing peer-engine linkage gap** for some ratio anomalies (empty `source_observation_ids` / PDF fields). They are reported transparently; not fabricated.

---

## 6. Frozen baseline confirmation

SHA-256 checks passed for Phase 13 findings/evidence/results, Phase 14 peer results/summary, expanded observations, canonical readiness, Stage B, Phase 16 readiness.  
Canonical peer participate count remains **23**. Phase 13 unified findings remain **313**.

---

## 7. Artefact paths

### Phase 17A
- `gate_review_report.md`
- `company_gate_decisions.csv`
- `gate_evidence.csv`
- `eligibility_comparison.csv`
- `limitations.md`
- `validation_checks.csv`
- `gate_review_summary.json`
- `peer_cell_detail_stage_b.csv`

### Phase 17B
- `experimental_run_summary.json`
- `experimental_methodology.md`
- `experimental_eligibility_overlay.csv`
- `new_findings.csv`
- `finding_comparison.csv`
- `evidence_validation.csv`
- `experimental_coverage.csv`
- `experimental_peer_results.csv` / `experimental_cross_results.csv` / `experimental_historical_results.csv`
- `experimental_finding_evidence.csv`
- `validation_checks_17b.csv`
- `derived/experimental_observations.csv`
- `derived/financial_ratios.csv`
- `derived/temporal_metrics.csv`
- `phase17_completion_report.md` (this file)

---

## 8. What remains frozen / not done

- Phases 4–16 artefacts not modified.
- Canonical eligibility CSV not rewritten (overlay only).
- Phase 13/14 findings not overwritten.
- No detector algorithm/threshold changes.
- No UI changes.
- ADMM/PSO not promoted.
- Residual ACPL/CHCC/FML/GATM unit issues out of scope.
