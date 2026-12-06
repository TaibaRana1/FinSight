# 2. Recalculated Dataset Statistics

**Computed:** 2026-12-06 · **Artifact:** `_phase1_recalc.json`  
**Method:** Live file reads only; no dataset writes.

## Corpus inventory

| Source file / path | Count | Notes |
|---|---:|---|
| `data/ccai/phase11/pdf_access_allowlist_v1.json` allowlist entries | **122** | All 122 files present on disk |
| `data/ccai/phase11/research_universe_companies_v1.json` | **34** | Research universe |
| CCAI selectable (excl. non-selectable) | **33** | Matches prior brief |
| `data/ccai/phase11/metadata_catalogue*.json` companies | **20** | Catalogue subset ≠ full universe |
| Stage B observations (`PHASE15_CORRECTED_OBSERVATIONS`) | **8,154** | Unchanged vs prior brief |
| Current-period rows (`period_role` / CUR) | **4,091** | |
| Comparative-period rows | **4,063** | |
| Usable current absolute-PKR (`analysis_value_pkr` present) | **3,347** | **Was 3,694 in prior brief — superseded** |
| Distinct standardized metrics | **28** | |

## Finding corpora (frozen — do not modify)

| Corpus | Findings |
|---|---:|
| Phase 13 unified | 313 |
| Phase 14 peer | 177 |
| Phase 17 experimental | 52 |

## Delta vs previously reported statistics

| Claim | Prior | Actual | Action |
|---|---:|---:|---|
| Annual report PDFs | 127 | **122** allowlist + on-disk | Treat 122 as authoritative for CCAI PDF access |
| Usable CUR absolute-PKR | 3,694 | **3,347** | Use 3,347 for planning density |
| Stage B rows | 8,154 | 8,154 | Confirmed |
| Universe / selectable | 34 / 33 | 34 / 33 | Confirmed |
| Metrics | 28 | 28 | Confirmed |

## Directory inspection summary

| Path | Role | Cause-ID use |
|---|---|---|
| `data/raw/` | Mid / sample inputs | Not primary PSX multi-year store |
| `data/processed/` | Mid pipeline outputs | Ratio/extract patterns; not Stage B history |
| `data/ccai/` | Research corpora Phases 11–19 | **Primary** Stage B + linkage + PDF allowlist |
| Report Trust outputs under Mid | Claims + verification | Evidence **pattern** reuse; different corpus |
| Phase 1–19 artifacts under `docs/ccai/` | Research documentation | Context only |

## Implication

Density is slightly lower than the earlier planning brief (usable PKR 3,347 vs 3,694), but consecutive-year eligibility for core IS/BS/CF metrics on Tier A tracks remains intact. Planning must not rely on the obsolete 3,694 / 127 figures.
