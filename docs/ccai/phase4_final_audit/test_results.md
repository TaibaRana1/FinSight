# Test Results

## Command executed (audit)

```bash
python -m pytest scripts/ccai/test_phase1_guardrails.py \
  scripts/ccai/test_phase2_data_layer.py \
  scripts/ccai/test_phase3_api.py \
  scripts/ccai/test_phase4_frontend.py -q --tb=line
```

## Outcome — VERIFIED executed

**70 passed, 0 failed, 16 subtests passed** (runtime ~96s).

| Suite | Focus | Result |
|---|---|---|
| Phase 1 | Frozen hashes, readonly guard, registry, `/ccai` present | PASS |
| Phase 2 | Data layer, derived artefacts, Flask isolation | PASS |
| Phase 3 | 8 APIs, auth, filters, no writes | PASS |
| Phase 4 | SPA shell, assets, Mid nav, API client contracts, docs exist | PASS |

## Manual / probe checks (not pytest)

- Coverage live counts match reference expectations (`discrepancies: {}`).  
- Mid-1/Mid-2/CCAI HTTP 200; Enterprise `:3000` HTTP 200.  
- Health without role → 400 `ROLE_REQUIRED`.  
- Finding ID ambiguity count = 0; orphan finding tickers = 0.

## Coverage gaps (no new tests added this audit)

Per instructions: add tests only if important gaps exist; audit preferred reporting over expanding suite mid-audit.

Documented gap **M4:** no browser E2E for forced API failure / empty filter DOM. Recommended as Phase 5 hardening, not blocking FYP demo.
