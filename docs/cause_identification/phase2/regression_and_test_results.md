# 10. Regression and Test Results

## Phase 2 suite

```bash
python -m unittest discover -s scripts/cause_identification/phase2/tests -v
```

**21 tests OK** (robust stats, scenario detection, frozen Phase 1 integration).

## Phase 1 suite (must remain green)

```bash
python -m unittest discover -s scripts/cause_identification/tests -v
```

**25 tests OK**

## CCAI regression

```bash
python -m unittest scripts.ccai.test_phase1_guardrails scripts.ccai.test_phase2_data_layer -v
```

**38 tests OK**

## Baseline total

Prior baseline cited as 63 (25 Phase 1 + 38 CCAI). After Phase 2: **25 + 21 + 38 = 84** passing related tests. Phase 1 baseline checks remain intact.
