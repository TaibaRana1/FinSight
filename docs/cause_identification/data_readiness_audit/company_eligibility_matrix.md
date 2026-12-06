# 9. Company Eligibility Matrix

**Source:** `_phase1_recalc.json` → `company_eligibility`  
**Rule:** Metric-level / family-level bands on consecutive same-basis years with usable CUR `analysis_value_pkr`. Companies are **not** discarded for a single missing metric.

## Band definitions (per statement family)

| Band | Meaning |
|---|---|
| Fully eligible | Consecutive run supports family MVP (≥5 IS/BS target years where required; CF ≥3; cross = strong IS+BS+CF together) |
| Partially eligible | Usable shorter consecutive run (≥3) |
| Minimally eligible | At least one YoY pair (≥2) on some metrics |
| Not eligible | No consecutive usable pair for that family |

## Unique companies by family

### Income statement

| Band | Companies |
|---|---|
| Fully | DGKC, FCCL, KML, KOHC, KTML, MLCF, NCL, NML, PIOC, SFL |
| Partially | ATRL, BWCL, FATIMA, KAPCO, POWER, SEARL |
| Minimally | ANL, FFC, FML, HCAR, NATF, SNGP, SYS |
| Not | ACPL, CHCC, EFERT, GATM, HUBC, INDU, NRL, PRL *(plus sparse)* |

### Balance sheet

| Band | Companies |
|---|---|
| Fully | DGKC, FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL |
| Partially | ATRL, BWCL, FATIMA, KAPCO, SEARL |
| Minimally | ANL, FFC, FML, HCAR, NATF, PIOC, PRL, SNGP, SYS |
| Not | ACPL, CHCC, EFERT, GATM, HUBC, INDU, NRL, POWER, … |

### Cash flow

| Band | Companies |
|---|---|
| Fully | FCCL, KOHC, KTML, MLCF, NCL, NML, SFL |
| Partially | ATRL, FATIMA, KAPCO, KML, PIOC, POWER, SEARL |
| Minimally / Not | Many remaining selectable tickers (SYS, HUBC, EFERT, …) |

### Cross-statement (IS + BS + CF together)

| Band | Companies |
|---|---|
| Fully | **FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL** |
| Partially | ATRL, DGKC, FATIMA, KAPCO, PIOC, SEARL |
| Not / minimal | Remainder of universe |

## Evidence-grounded explanations (eligibility)

| Band | Rule |
|---|---|
| Fully | Eligible track years have Stage B PDF path + page on cited observations (prior probe 62/62 year-keys on dense tracks) |
| Partial | Some metrics/years lack page refs → label **unverified** for those lines |
| Not | Do not claim evidence-grounded narrative |

Phase 14 OID gaps (56/177 consolidated-only linkage) do **not** gate Stage B bridges; they gate “attach to Phase 14 finding” only.

## Recommended first implementation set

1. **Cross fully eligible:** FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL — one basis track each.  
2. **Optional partial:** ATRL, FATIMA, SEARL for ≥3-year demos.  
3. **IS-only pilots:** DGKC, PIOC may run income bridges without full CF suite.

See also: [eligible_company_list.md](./eligible_company_list.md), [ineligible_company_list.md](./ineligible_company_list.md).
