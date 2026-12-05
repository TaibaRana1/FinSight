# FinSight Mid-2 Completion Notes

## What changed

1. **Data ingestion** (`data_ingestion/`)
   - PDF statement extraction with confidence / `needs_review` flags
   - Multi-source loaders for annual PDFs, quarterly/other PDFs, news, market, industry
   - Independent reference store from AR2024 originals vs AR2025 restated generation data

2. **Report generation** (`report_generation/`)
   - Restored under Final iteration with correct data paths
   - Multi-agent flow: Retriever → Reasoning → Consistency → Writer
   - Comprehensive 12-section report; deterministic fallback clearly labeled when no API key
   - Root `report_generation/` now delegates here (path bug fixed)

3. **Claim extraction** (`claim_extraction/extract.py`)
   - Local-window metric binding
   - Net profit growth vs revenue growth disambiguation
   - Qualitative claims + optional LLM assist
   - External extractor updated similarly

4. **Verification** (`initial_verification/`)
   - Independent reference verification + mode labels
   - Logical consistency checks
   - Refinement loop with preserved attempts (does not silently rewrite numbers)
   - UI gold file remains generation-store verification; independent results saved separately

5. **Orchestration**
   - `pipeline_mid2.py` end-to-end runner
   - `tests/test_mid2_core.py`

## Known limitations

- PDF table extraction from scanned/complex annual reports is heuristic; uncertain values stay `needs_review`.
- News/market/industry containers are extensible; market observations may be empty until curated.
- Independent verification for FY2025 is **limited-independence** (same filing family). FY2024 originals provide true dual-source checks where restatements exist.
- Multi-agent Writer uses Anthropic only when `ANTHROPIC_API_KEY` is set; otherwise deterministic multi-agent composition is used and labeled as such.
- No SFT/RL training in Mid-2 (out of scope).
- Qualitative claims are extracted but marked Unverifiable pending richer evidence linking.

## Commands

```bash
cd "FinSight Final iteration"

# Ingestion + reference store (optional PDF limit for speed)
python -m data_ingestion.main --pdf-limit 2

# Classic processing
python data_processing/main.py

# Report / claims / verify / refine end-to-end
python pipeline_mid2.py --skip-pdf-ingest --max-retries 1

# Tests
python -m pytest tests/test_mid2_core.py -q
```
