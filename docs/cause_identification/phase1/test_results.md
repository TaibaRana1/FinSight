# 9. Test Results

## Cause Identification Phase 1 suite

```text
python -m unittest discover -s scripts/cause_identification/tests -v
```

**Result: 25 tests OK**

| Suite | Coverage |
|---|---|
| `test_change_detection.py` | Hand-calc YoY, zero prior, negatives, basis mismatch, gaps, missing evidence |
| `test_eligibility.py` | Consecutive runs, aliases, duplicates, unsupported metrics, metric-level company rollup |
| `test_phase1_integration.py` | Stage B row count, Tier A eligibility, KOHC revenue independent check, pipeline |

## Existing FinSight / CCAI regression

```text
python -m unittest scripts.ccai.test_phase1_guardrails scripts.ccai.test_phase2_data_layer -v
```

**Result: 38 tests OK** (frozen hashes, observations, registry, evidence, Flask route isolation)
