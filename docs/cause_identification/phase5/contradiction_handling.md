# 6. Contradiction Handling

Conflicts are **retained**, never silently discarded.

## Detected conflict types

1. **supportive_vs_unsupported_relationships** — same anomaly context has both supportive Phase 4 classes and `UNSUPPORTED` evaluations  
2. **directional_contradiction** — Phase 4 reason/evidence_strength indicates contradicted directions  
3. **math_with_unsupported_context** — Direct mathematical identity coexists with unsupported cross-statement evaluations (math still explains composition only)

## Effects

- Conflicts become `::C05` claims with both supporting and contradictory evidence IDs  
- Classifier may downgrade ASSOCIATION_SUPPORTED / DIRECT (when conflict flag set) to PARTIALLY_SUPPORTED  
- Narrative limitations note that contradictory evidence was kept  

Count in this run: **45** contradictory evidence cases.
