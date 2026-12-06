# Test Results (Phase 4.1)

## Command

```bash
python -m pytest scripts/ccai/test_phase1_guardrails.py \
  scripts/ccai/test_phase2_data_layer.py \
  scripts/ccai/test_phase3_api.py \
  scripts/ccai/test_phase4_frontend.py \
  scripts/ccai/test_phase4_1_remediation.py -q --tb=line
```

## Outcome (executed)

**81 passed, 0 failed, 16 subtests passed** (~50s).

| Suite | Result |
|---|---|
| Phase 1 guardrails | PASS |
| Phase 2 data layer | PASS |
| Phase 3 API | PASS |
| Phase 4 frontend | PASS |
| Phase 4.1 remediation | PASS |

## Module smoke (in 4.1 tests)

- `/mid1`, `/mid2`, `/ccai` → 200  
- `/api/ccai/health` with role → 200  
- `enterprise/src/app/api/analyze/route.ts` present  

## New coverage in `test_phase4_1_remediation.py`

- Phase 14 linkage meta 56/121/177  
- Coverage `phase14_observation_linkage`  
- Derived JSON report  
- Observation `value_semantics`  
- Mid templates without hardcoded localhost; env injection  
- Flask port helper  
- Compare/H3 frontend contract tokens  
- ROLE_REQUIRED + RBAC plan doc present  
