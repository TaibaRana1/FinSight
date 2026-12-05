# FinSight Iteration 2 — Architecture & Completed Modules

**Snapshot date:** 2026-11-17  
**Company demo dataset:** Systems Limited (`SYS`), consolidated, PKR, annual FY2024 / FY2025  
**Status:** Preserved before next development phase

---

## 1. Pipeline overview

```
Source PDFs (annual reports)
    → Raw dataset (SYS_annual.json)
    → Data Processing (clean → validate → metrics)
    → Report Generation (template writer)
    → Claim Extraction (regex)
    → Initial Verification (rule-based)
```

No Streamlit UI in this iteration. No LLM required for the working path (template report + regex claims + Python verification).

---

## 2. Project layout

```
FinSight Final iteration/
├── data_processing/          # clean.py, validate.py, metrics.py, main.py
├── report_generation/        # writer.py, main.py
├── claim_extraction/         # extract.py, main.py
├── initial_verification/     # rules.py, verify.py, main.py
├── data/
│   ├── raw/SYS/SYS_annual.json
│   ├── clean/SYS_cleaned.json, SYS_validation.json
│   ├── metrics/SYS_metrics.json, SYS_pipeline_summary.json
│   ├── reports/              # original company PDF filings
│   ├── reports/generated/    # SYS_FY2025_report.txt/.json
│   ├── claims/SYS_FY2025_claims.json
│   └── verification/SYS_FY2025_verification.json
└── ITERATION2_ARCHITECTURE.md
```

---

## 3. Completed modules

| Module | Responsibility | Key outputs |
|---|---|---|
| **Data collection** | Manual extraction from Annual Report 2024 & 2025 into structured raw JSON | `data/raw/SYS/SYS_annual.json` |
| **Data processing** | Load/clean/validate; compute 5 metrics in Python (no LLM) | `SYS_cleaned.json`, `SYS_validation.json`, `SYS_metrics.json` |
| **Report generation** | Template narrative from cleaned + metrics; evidence IDs on numbers | `data/reports/generated/SYS_FY2025_report.*` |
| **Claim extraction** | Regex extraction of numerical claims from generated report | `data/claims/SYS_FY2025_claims.json` (13 claims) |
| **Initial verification** | Compare claims to cleaned facts + computed metrics; temporal/evidence checks | `data/verification/SYS_FY2025_verification.json` |

### Metrics computed (Python only)

1. Revenue growth  
2. Gross profit margin  
3. Net profit margin  
4. Debt-to-equity (total liabilities / total equity)  
5. Current ratio  

FY2025 headline results used in this iteration: **19.15%**, **27.88%**, **13.73%**, **0.55**, **2.68**.

### Verification statuses

- **Supported** — claim agrees with independently established value within unit-aware tolerance  
- **Contradicted** — evidence exists but claim materially conflicts  
- **Unverifiable** — missing/ambiguous evidence or temporal mismatch  

Live verification result preserved with this iteration: **13 Supported / 0 Contradicted / 0 Unverifiable**.

---

## 4. Design rules preserved

- Do not mix annual and quarterly figures.  
- Do not invent numbers; do not zero-fill missing values.  
- Do not silently rewrite source values when validation fails — flag instead.  
- LLM is never used to calculate or verify numbers.  
- Evidence IDs and PDF page references are preserved through the pipeline.  
- FY2024 working values use AR2025 restated comparatives (cross-check metadata retained).

---

## 5. How to re-run this iteration

```bash
cd "FinSight Final iteration/data_processing"
python main.py

cd "../report_generation"
python main.py

cd "../claim_extraction"
python main.py

cd "../initial_verification"
python main.py
```

`initial_verification/main.py` also runs controlled negative tests on temporary claim copies and must not modify original datasets.

---

## 6. Snapshot location

A full project copy (code + datasets + verification outputs + source PDFs) is stored under:

`FinSight_snapshots/iteration2_verification_<timestamp>/`

See `FinSight_snapshots/ITERATION2_LATEST.txt` for the latest snapshot folder name.
