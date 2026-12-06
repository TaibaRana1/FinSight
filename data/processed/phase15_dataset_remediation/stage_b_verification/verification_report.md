# Phase 15 Stage B — Independent Verification Audit

**Audit type:** read-only  
**Generated (UTC):** `2026-12-06T15:45:19.172835+00:00`  
**Stage B version:** `phase15_remediation_v1`  
**Auditor artefacts:** `data/processed/phase15_dataset_remediation/stage_b_verification/`

This audit does **not** trust Stage B’s own `validation_checks.csv` without re-checking underlying records and PDFs.

---

## 1. Executive recommendation

**SAFE_FOR_SUBSEQUENT_EXPERIMENTS**

| Class | Corrections (n=777) | Quarantines (n=18) |
|---|---:|---:|
| VERIFIED | 777 | 18 |
| PARTIALLY_VERIFIED | 0 | 0 |
| UNVERIFIED | 0 | 0 |
| INCORRECT | 0 | 0 |

Insufficient source evidence (independent): **0** / 777  
Baseline integrity failures: **0**

---

## 2. Baseline integrity (originals unchanged)

| Check | Status |
|---|---|
| Expanded observations SHA-256 matches Stage B manifest | PASS |
| Expanded companies SHA-256 matches manifest | PASS |
| Canonical readiness SHA-256 matches manifest | PASS |
| Original observation core fields unaltered in corrected copy | PASS |
| Observation row count still 8136 | PASS |
| Company count still 34; PSO absent; ADMM zero obs | PASS (see `baseline_integrity_checks.csv`) |

Full detail: `baseline_integrity_checks.csv`.

---

## 3. Claimed vs independent counts

| Metric | Claimed | Independent |
|---|---:|---:|
| ILP unit corrections | 310 | 310 |
| LUCK unit corrections | 449 | 449 |
| Source-verified corrections (unit+rebind) | 777 | 777 |
| Rebind rows | 18 | 18 |
| Quarantine rows | 18 | 18 |
| LUCK revenue note quarantines | 4 | 4 |
| Usable companies | 31→33 | 31→33 |
| Usable current abs-PKR obs | 3305→3694 | 3305→3694 |

---

## 4. Unit parser (U+2018 without regressions)

Independent `detect_unit` cases: **11/11 passed**  
(see `unit_parser_checks.csv`). Confirmed: `(Rupees ‘000)`, `(PKR in ‘000’)`, ASCII/`’` variants, million/absolute preservation, bare `000` not treated as unit.

---

## 5. Correction verification method

For each of the **759** unit corrections and **18** rebinds:

1. Link to original observation id (or `source_observation_id` for rebinds).
2. Re-read PDF page text independently via PyMuPDF.
3. Confirm thousand header on page / ±2 window.
4. Confirm extracted/rebound numeric token appears on the page.
5. Confirm `remediation_analysis_value_pkr == original_numeric × 1000`.
6. Reject note-reference values.

Verdict distribution: VERIFIED: **777**

Detail: `correction_verification.csv`, `source_evidence_checks.csv`.

---

## 6. Quarantine verification

All **18** quarantine rows checked:

- Present in corrected observations with `quarantine_flag=yes`
- Empty remediation analytic value
- `remediation_availability_status` not `available`
- Cannot enter usable analytics under independent usable definition
- Revenue `31.1` note refs: **4** (expected 4); never analytic: PASS

Verdict distribution: VERIFIED: **18**

Detail: `quarantine_verification.csv`.

---

## 7. Duplicates

- Duplicate observation ids: none
- Duplicate analytic company-year-basis-metric keys: **0**

Detail: `duplicate_checks.csv`.

---

## 8. Frozen eligibility & Phase 13/14

| Capability | Required | Observed |
|---|---:|---:|
| Peer | 23 | 23 |
| Cross | 31 | 31 |
| Historical | 25 | 25 |
| Evidence | 33 | 33 |

Phase 13/14 key artefacts present (`unified_findings.csv` n=313, `finding_evidence.csv` n=717, Phase 14 summary/report).  
Independent pytest re-run: `14 passed in 0.80s` (passed=True).

---

## 9. Corrections lacking sufficient source evidence

Count with `sufficient_source_evidence=no`: **0**

None identified under independent PDF header+value+math criteria.


---

## 10. Non-VERIFIED / INCORRECT findings

No PARTIALLY_VERIFIED, UNVERIFIED, or INCORRECT correction/quarantine rows.


---

## 11. Final assessment

Independent verification **supports** Stage B for unrestricted downstream use.

Recommendation: **SAFE_FOR_SUBSEQUENT_EXPERIMENTS**

Conditions / caveats:
- Use `corrected_observations.csv` with remediation fields; do not treat quarantined rows as analytic.
- Frozen Phase 13/14 eligibility and findings remain authoritative until a separate readiness recompute is commissioned.
- Residual ACPL/CHCC/FML/GATM unit issues were out of Stage B scope and remain in the frozen expanded file.
- ADMM remains a zero-observation shell; PSO remains outside the 34-company universe.
