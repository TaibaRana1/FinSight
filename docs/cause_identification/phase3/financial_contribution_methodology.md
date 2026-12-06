# 3. Financial Contribution Methodology

## Inputs

- Phase 1 change endpoints → levels for previous/current years  
- Phase 2 records with classification ∈ {ANOMALOUS, WATCH} only  

## For each priority anomaly

1. Find identities whose **target_metric** matches the anomaly metric.  
2. Load required component levels (same company, basis, years).  
3. Compute Δcomponent and signed contribution = coefficient × Δcomponent.  
4. Reconstruct Σ signed contributions; residual = actual Δtarget − reconstructed.  
5. Classify DIRECT / PARTIAL / … per rules.  

## Gross profit example (brief values, Stage B signs)

| Item | Previous | Current | Δ | Signed contribution |
|---|---:|---:|---:|---:|
| Revenue | 1000 | 1200 | +200 | +200 |
| COS (signed) | −700 | −850 | −150 | −150 |
| Gross profit | 300 | 350 | +50 | — |

Percentages (only if reconciled and Δtarget ≠ 0): 200/50×100 = 400%, −150/50×100 = −300%.

## Partial identities

Signed contributions for known components are reported; **contribution percentages are omitted** because the bridge is incomplete by design.
