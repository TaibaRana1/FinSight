# Phase 11A — Company Coverage & Financial-Year Metadata Correction

**Date (UTC build):** see `data/processed/phase11/company_coverage_metadata.csv` `metadata_generated_utc`  
**Mode:** Metadata correction only — no detection reruns, no observation-value edits, no Phase 4–10 output overwrites.

## Original metadata problems

1. **Catalog ≠ experiment participation.** Documentation/catalog language implied broad “20 companies” analysis while primary Phase 7 scores **14** companies.
2. **ANL false completeness.** `phase6/companies.csv` and `phase6/peer_groups.csv` labelled ANL `complete_fy2021_2025` while current-period observations exist only for **FY2021–FY2022**.
3. **PDF completeness ≠ research-usable completeness.** Companies can have five years of rows that are `unit_unknown` only (ILP, LUCK) and still appear “complete” if judged by PDF collection or raw row presence.
4. **Collapsed coverage states.** Collected reports, processed extractions, available-PKR metrics, ratios, peer eligibility, and Phase 7 participation were easy to conflate.

## What was done

- Recorded SHA256 hashes of monitored Phase 6–10 artefacts → `pre_phase11_source_integrity_hashes.csv`.
- Built authoritative coverage tables from **actual** Phase 6 observations/ratios + stored Phase 7 results + PDF/catalog inventory.
- Created validation script that fails on overstated completeness / inconsistent participation.
- Added clarification notes to historical docs; **did not** rewrite Phase 7–10 experimental numbers or Phase 6 observation values.
- **Did not** modify `phase6/companies.csv` rows (legacy labels preserved; Phase 11 is authoritative).

## Verified counts (from Phase 11 metadata + validation)

| Question | Count |
| --- | ---: |
| Companies in catalog | **20** |
| With ≥1 financial observation | **19** (ADMM: 0) |
| With complete FY2021–2025 **available absolute-PKR** coverage | **11** |
| With current observation row each target year (incl. unit_unknown-only) | see `has_current_observation_each_target_year` |
| Peer-eligible under current n≥4 bucket rule | **14** |
| Primary Phase 7 participants (stored results) | **14** |

### ANL correction

| Field | Legacy (phase6) | Phase 11A |
| --- | --- | --- |
| `complete_fy2021_2025` | `complete_fy2021_2025` / yes-equivalent | **no** |
| Available observation years | metadata said 2021–2025 complete | **2021;2022** |
| Phase 7 participant | yes (FY2021–2022 cells) | **yes** (documented; not removed) |

FY2023–FY2025 PDFs may exist on disk, but usable current-period observations for those years are absent in Phase 6 (page-finder / extraction gap). Observations were **not** invented.

### Companies not in primary Phase 7 (and why)

| Company | Exclusion reason (Phase 11) |
| --- | --- |
| ADMM | no local PDFs / no observations |
| ACPL | max comparable peer bucket size 3 (unconsolidated bases) |
| DGKC | max comparable peer bucket size 3 (consolidated+unconsolidated) |
| MLCF | max comparable peer bucket size 3 (consolidated+unconsolidated) |
| LUCK | zero available ratios (unit_unknown dominant) |
| ILP | zero available ratios (unit_unknown dominant) |

**Not changed in 11A:** reporting-basis labels, unit scaling, peer algorithm, thresholds.

### Complete FY2021–2025 (available absolute-PKR) companies (n=11)

`BWCL`, `DGKC`, `FCCL`, `KML`, `KOHC`, `KTML`, `MLCF`, `NCL`, `NML`, `PIOC`, `SFL`.

Note: **DGKC** and **MLCF** can have complete available-PKR year coverage and still be **excluded from primary Phase 7** because comparable peer-bucket size under current reporting-basis labels is &lt; 4. Completeness ≠ peer participation.

Companies with a current observation row in each target year but **not** complete available-PKR coverage include e.g. `CHCC`, `FML`, `GATM`, `ILP`, `LUCK` (see `has_current_observation_each_target_year` vs `complete_fy2021_2025` in the metadata CSV).

## Metric / statement coverage

Phase 11 `company_year_coverage.csv` records per year:

- income / balance sheet / cash flow availability among available-PKR metrics  
- core cross-statement set: revenue, PAT, OCF, total assets, equity  
- ratio availability and Phase 7 cell membership  

This preserves the data foundation for peer detection, cross-statement investigation, and evidence tracing **without** claiming missing metrics exist.

## Files created

1. `data/processed/phase11/company_coverage_metadata.csv`  
2. `data/processed/phase11/company_year_coverage.csv`  
3. `data/processed/phase11/coverage_validation_report.md`  
4. `data/processed/phase11/coverage_methodology.md`  
5. `data/processed/phase11/pre_phase11_source_integrity_hashes.csv`  
6. `scripts/build_phase11_coverage.py`  
7. `scripts/validate_phase11_coverage.py`  
8. `docs/research/PHASE11_COMPANY_COVERAGE_CORRECTION.md` (this file)  
9. Clarification notes (below)

## Files intentionally preserved (unchanged)

- All Phase 4–10 experimental CSVs (anomaly flags, Jaccard, explanations, observation values).  
- Annual report PDFs.  
- `phase6/companies.csv` / `peer_groups.csv` legacy status strings (historical).  
- Detection thresholds and peer-group code behaviour.

## Validation

`python scripts/validate_phase11_coverage.py` → **0 failed checks** (1 warning: legacy ANL overstatement in phase6).  
Source integrity hashes for monitored Phase 6–10 files: **unchanged**.

## Remaining unresolved issues (out of 11A scope)

1. Separate vs unconsolidated basis harmonization (needed before DGKC/MLCF can join n=4 separate-style panels).  
2. Unit resolution for ILP/LUCK.  
3. ANL FY2023–2025 extraction/OCR.  
4. PPE fields for Phase 8 R5.  
5. Any future Phase 7 rerun must be a **new** experiment folder — not a silent overwrite.

## Impact on historical claims

Phase 7–10 **results** remain valid as stored. Interpretive claims that said or implied “20 companies analysed in peer detection” or “ANL complete FY2021–2025 observations” should cite **Phase 11** coverage metadata going forward.
