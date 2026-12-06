# Phase 16 – Research Readiness Reassessment

**Generated (UTC):** `2026-12-06T15:47:56.543905+00:00`  
**Authoritative input:** `data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv`  
**Verification:** `SAFE_FOR_SUBSEQUENT_EXPERIMENTS`  
**Scope:** Readiness reassessment only — **no** finding regeneration, **no** Phase 4–15 modifications, **no** auto-promotion.

---

## Final answers

1. **Is the corrected dataset ready for new experiments?** **Yes** (verified Stage B; quarantines excluded; frozen gates preserved).
2. **Which companies gained usable data?** **ILP, LUCK** (ILP/LUCK absolute-PKR recovery).
3. **Did any companies become newly eligible (auto)?** **No.** Data now **supports** participation for: peer `['ILP', 'LUCK']`; cross `['ILP', 'LUCK']`; hist `['ILP', 'LUCK']`; evidence `[]` — **manual gate review required; not promoted**.
4. **Which detectors have sufficient frozen coverage?** Peer (23), cross (31), historical (25), evidence (33) — all retain frozen participate panels.
5. **Which industries support statistically meaningful peer comparisons (primary n≥4, harmonized basis)?** `['cement', 'textile']` (extended n=3 candidates: `['cement', 'fertilizer', 'refinery']`).
6. **Limitations:** ADMM shell; PSO catalogue-only; residual unit_unknown (ACPL/CHCC/FML/GATM); thin industries &lt;3 issuers; LUCK consol note-id quarantines/rebinds; frozen findings not updated.
7. **Which experiments should be rerun?** Only **after** explicit manual promotion of ILP/LUCK (or other) gates: optional peer/cross/historical on Stage B data. Do not imply Phase 13/14 findings changed.
8. **Which original findings must remain frozen?** All Phase 13 (313 findings / 717 evidence) and Phase 14 (177 peer findings; 23-gate panel).

---

## Task 1 – Corrected dataset input

| Check | Result |
|---|---|
| Stage B observations + inventory + quarantine + manifest | present |
| Independent verification SAFE | SAFE_FOR_SUBSEQUENT_EXPERIMENTS |
| Original expanded obs SHA matches Stage B manifest | pass |
| Quarantined rows excluded from usable | True |
| Observation IDs unique | True |
| Usable analytic keys unique | True |
| Source-verified corrections | 777 |

Usable definition: current period, `quarantine_flag≠yes`, remediation availability `available`, non-empty absolute-PKR remediation/original analysis value, currency PKR. Unknown-unit rows without remediation values do **not** count.

---

## Task 2 – Capability reassessment (data-supported vs frozen)

| Capability | Frozen participate | Phase16 data supports | Newly data-supported (not promoted) |
|---|---:|---:|---|
| Peer-relative | 23 | 25 | ['ILP', 'LUCK'] |
| Cross-statement | 31 | 33 | ['ILP', 'LUCK'] |
| Historical | 25 | 27 | ['ILP', 'LUCK'] |
| Evidence | 33 | 33 | [] |

Frozen gates remain the authority for any detection rerun until a future phase explicitly updates `canonical_capability_readiness.csv`.

---

## Task 3 – Special review

### ILP
- Usable obs: 155; years: `2021;2022;2023;2024;2025` (consec=5)
- Frozen participate peer/cross/hist/evid: no/no/no/yes
- Phase16 data supports peer/cross/hist/evid: yes/yes/yes/yes
- Classes peer/cross/hist/evid: Ready / Ready / Ready / Ready
- Auto-promoted: **no**. Gate actions: peer=`data_supports_participation_manual_review_required_no_auto_promote`

### LUCK
- Usable obs: 234; years: `2021;2022;2023;2024;2025` (consec=5)
- Frozen participate peer/cross/hist/evid: no/no/no/yes
- Phase16 data supports peer/cross/hist/evid: yes/yes/yes/yes
- Classes peer/cross/hist/evid: Ready / Ready / Ready / Ready
- Auto-promoted: **no**. Gate actions: peer=`data_supports_participation_manual_review_required_no_auto_promote`

### ADMM
- Usable obs: 0; years: `` (consec=0)
- Frozen participate peer/cross/hist/evid: no/no/no/no
- Phase16 data supports peer/cross/hist/evid: no/no/no/no
- Classes peer/cross/hist/evid: Not Ready / Not Ready / Not Ready / Not Ready
- Auto-promoted: **no**. Gate actions: peer=`remain_excluded_shell`

### ACPL / CHCC / FML / GATM (residual units)
- **ACPL**: usable=25; residual_unit_unknown=202; frozen peer=yes; phase16 peer data=yes; consec=1
- **CHCC**: usable=23; residual_unit_unknown=180; frozen peer=yes; phase16 peer data=yes; consec=1
- **FML**: usable=51; residual_unit_unknown=148; frozen peer=yes; phase16 peer data=yes; consec=2
- **GATM**: usable=76; residual_unit_unknown=122; frozen peer=yes; phase16 peer data=yes; consec=1

### PSO
- Outside expanded 34; catalogue-only; missing P&L/revenue gate — **not** assessed for detector participation.

---

## Task 4 – Peer-group reassessment (harmonized standalone)

Rules preserved: same industry; consol isolated; separate|unconsolidated→standalone; primary n≥4; extended n=3 requires ≥2 methods if scored; industries &lt;3 excluded.

| Industry | Issuers | Primary n≥4 cells | Extended n=3 cells | Meaningful primary? |
|---|---:|---:|---:|---|
| automobile | 2 | 0 | 0 | no |
| cement | 10 | 6 | 4 | yes |
| fertilizer | 3 | 0 | 2 | no |
| food_consumer | 1 | 0 | 0 | no |
| oil_gas_marketing | 1 | 0 | 0 | no |
| pharmaceuticals | 1 | 0 | 0 | no |
| power_generation | 2 | 0 | 0 | no |
| refinery | 3 | 0 | 1 | no |
| technology | 1 | 0 | 0 | no |
| textile | 10 | 10 | 0 | yes |


Peer **coverage** (issuers with usable data) is broader than **statistically meaningful** primary n≥4 cells. Extended n=3 remains a strict track only.

Detail: `peer_cells_harmonized.csv`, `industry_peer_readiness.csv`.

---

## Task 5 – Before / after

| Metric | Frozen | Stage B / Phase16 |
|---|---|---|
| Usable companies | 31 | 33 |
| Usable current abs-PKR obs | 3305 | 3694 |
| Peer participate (gate) | 23 | **23 frozen** (data supports 25) |
| Cross participate (gate) | 31 | **31 frozen** (data supports 33) |
| Historical participate (gate) | 25 | **25 frozen** (data supports 27) |
| Evidence participate (gate) | 33 | **33 frozen** (data supports 33) |
| Phase 13 findings | 313 | **frozen unchanged** |
| Phase 14 peer findings | 177 | **frozen unchanged** |

Improved readiness **does not** change previously reported findings.

---

## Validation

See `validation_checks.csv` (21 pass / 0 fail).

---

## Artefacts

- `company_readiness.csv`
- `industry_peer_readiness.csv`
- `historical_coverage.csv`
- `indicator_availability.csv`
- `eligibility_changes.csv`
- `exclusion_register.csv`
- `baseline_comparison.csv`
- `peer_cells_raw_basis.csv`
- `peer_cells_harmonized.csv`
- `validation_checks.csv`
- `run_summary.json`
- `readiness_report.md` (this file)
