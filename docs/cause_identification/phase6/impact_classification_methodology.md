# Impact Classification Methodology

## Observed facts vs implications

Each row stores:

- `observed_facts` — values, direction, Phase 2 class  
- `historical_comparison` — prior-year comparison + Phase 5 class  
- `explanation` — potential implication text from rules  

`causation_asserted` is always `false`.

## Severity (documented thresholds)

| Severity | Rule |
|---|---|
| **ELEVATED** | ANOMALOUS + adverse category + Phase 5 in {MATH, PARTIAL, ASSOCIATION} + no conflict |
| **MODERATE** | WATCH + adverse + strong Phase 5; or ANOMALOUS + adverse + POSSIBLE/UNRESOLVED; or ANOMALOUS + strong + conflict |
| **LIMITED** | Relief categories; or WATCH + POSSIBLE/UNRESOLVED adverse |
| **NOT_ASSIGNED** | INSUFFICIENT_EVIDENCE / NO_APPLICABLE_IMPACT_RULE |

WATCH vs ANOMALOUS labels from Phase 2 are preserved unchanged.

## Evidence completeness

| Indicator | Meaning |
|---|---|
| COMPLETE | Values present and (math/partial contributions or supportive Phase 4 links) |
| PARTIAL | Values present; weaker Phase 5/3/4 support |
| INSUFFICIENT | Phase 5 insufficient or missing values |
