# Phase 17A — Gate Review Report (ILP & LUCK)

**Generated (UTC):** `2026-12-06T15:55:44.861566+00:00`  
**Authoritative analytics:** Stage B corrected observations (independently verified SAFE)  
**Frozen gates authority:** `canonical_capability_readiness.csv` (not overwritten)  
**Rules applied:** existing Phase 12B / 13 / 14 requirements only — **no new rules invented**

---

## Distinction

| Layer | Meaning |
|---|---|
| Data availability | Stage B usable absolute-PKR observations exist |
| Detector eligibility | Existing readiness rules satisfied → may `PROMOTE` |
| Detection results | Only produced in Phase 17B if promoted — **not implied by data** |

---

## Existing eligibility requirements (authoritative)

### Peer-relative
Phase12B/14: same industry; never mix consol vs standalone; separate|unconsolidated→standalone for grouping; eligible cell requires ≥3 issuers with ≥3 pairwise-common indicators; Ready if ≥2 eligible cells across ≥2 years; Partial if ≥1 cell; participate if Ready|Partial; primary scoring n≥4; extended n=3 multi-method

### Cross-statement
Phase12B freeze Audit A pairs; same company-year-basis; Ready ≥6 testable pairs; Partial ≥1; participate if Ready|Partial; no indicator substitution

### Historical
Phase12B: consecutive usable absolute-PKR years; Ready ≥3; Partial =2; participate if Ready|Partial (≥2); missing years not zero; same reporting basis for YoY in detector

### Evidence
Phase12B: ≥95% current rows fully traceable and ≥10 rows → Ready; ≥70% → Partial; participate if Ready|Partial; does not require absolute-PKR analytic usability

---

## LUCK safeguards

| Check | Result |
|---|---|
| Quarantine rows = 18 | 18 |
| Revenue note-ref quarantines = 4 | 4 |
| Quarantined rows usable? | 0 |
| `31.1` analytic in Stage B? | 0 |
| `31.1` available in frozen expanded? | 0 |
| Safeguards overall | PASS |

---

## ILP safeguards

| Check | Result |
|---|---|
| Unit corrections in verification | 310 |
| All VERIFIED | True |

---

## Gate decisions

| Company | Detector | Frozen | Decision | Class |
|---|---|---|---|---|
| ILP | peer_relative | no | **PROMOTE** | Ready |
| ILP | cross_statement | no | **PROMOTE** | Ready |
| ILP | historical | no | **PROMOTE** | Ready |
| ILP | evidence | yes | **DO_NOT_PROMOTE** | Ready |
| LUCK | peer_relative | no | **PROMOTE** | Ready |
| LUCK | cross_statement | no | **PROMOTE** | Ready |
| LUCK | historical | no | **PROMOTE** | Ready |
| LUCK | evidence | yes | **DO_NOT_PROMOTE** | Ready |

### Explanations

**ILP / peer_relative → PROMOTE**  
Meets existing Phase12B/14 peer participation requirements on Stage B data (eligible harmonized peer cells; quarantines excluded).  
Satisfied: `peer_class=Ready;eligible_harmonized_cells=7;industry=textile;appears_in_primary_n4_cell`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;separate;unconsolidated`

**ILP / cross_statement → PROMOTE**  
Meets existing cross-statement participation rule (testable_pairs=35, class=Ready) on Stage B.  
Satisfied: `testable_pairs=35;cross_class=Ready`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;separate;unconsolidated`

**ILP / historical → PROMOTE**  
Meets existing historical participation rule (consecutive usable years=5 ≥ 2) on Stage B.  
Satisfied: `consecutive_usable_years=5;hist_class=Ready;years=2021;2022;2023;2024;2025;multiple_bases_present_per_year_but_detector_keeps_basis_separate:2024,2025`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;separate;unconsolidated`

**ILP / evidence → DO_NOT_PROMOTE**  
Already frozen participate_evidence_explanations=yes; no additional promotion (evidence gate already open).  
Satisfied: `evid_class=Ready;traceable_pct=100.0;traceable_n=155`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;separate;unconsolidated`

**LUCK / peer_relative → PROMOTE**  
Meets existing Phase12B/14 peer participation requirements on Stage B data (eligible harmonized peer cells; quarantines excluded).  
Satisfied: `peer_class=Ready;eligible_harmonized_cells=10;industry=cement;appears_in_primary_n4_cell`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;unconsolidated`

**LUCK / cross_statement → PROMOTE**  
Meets existing cross-statement participation rule (testable_pairs=34, class=Ready) on Stage B.  
Satisfied: `testable_pairs=34;cross_class=Ready`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;unconsolidated`

**LUCK / historical → PROMOTE**  
Meets existing historical participation rule (consecutive usable years=5 ≥ 2) on Stage B.  
Satisfied: `consecutive_usable_years=5;hist_class=Ready;years=2021;2022;2023;2024;2025;multiple_bases_present_per_year_but_detector_keeps_basis_separate:2021,2022,2023,2024,2025`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;unconsolidated`

**LUCK / evidence → DO_NOT_PROMOTE**  
Already frozen participate_evidence_explanations=yes; no additional promotion (evidence gate already open).  
Satisfied: `evid_class=Ready;traceable_pct=100.0;traceable_n=243`  
Failed: `—`  
Years: `2021;2022;2023;2024;2025` · Bases: `consolidated;unconsolidated`


## Promotion summary

- Newly promoted company-detector combinations: **6**
- Proceed to Phase 17B? **YES**

## Other companies

No additional companies were evaluated for promotion in Phase 17A (scope = ILP, LUCK only).
Frozen participate panels remain 23 / 31 / 25 / 33 unless a future phase updates the canonical file.

## Validation

See `validation_checks.csv`.

---

# Phase 17B — Experimental Re-evaluation

**Executed:** yes  
**Promoted combinations:** 6  
**New findings (promoted companies only):** 52  
**Complete evidence:** 37/52  
**Frozen artefacts unchanged:** True  
**Validation:** 19 pass / 0 fail

### New findings by detector
{
  "peer_relative": 26,
  "cross_statement": 7,
  "historical": 19
}

### New findings by company
{
  "LUCK": 34,
  "ILP": 18
}

See `new_findings.csv`, `finding_comparison.csv`, `evidence_validation.csv`, `experimental_methodology.md`.

---

# Phase 17B — Experimental Re-evaluation

**Executed:** yes  
**Promoted combinations:** 6  
**New findings (promoted companies only):** 52  
**Complete evidence:** 37/52  
**Frozen artefacts unchanged:** True  
**Validation:** 19 pass / 0 fail

### New findings by detector
{
  "peer_relative": 26,
  "cross_statement": 7,
  "historical": 19
}

### New findings by company
{
  "LUCK": 34,
  "ILP": 18
}

See `new_findings.csv`, `finding_comparison.csv`, `evidence_validation.csv`, `experimental_methodology.md`.
