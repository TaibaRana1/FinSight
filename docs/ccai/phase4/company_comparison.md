# CCAI Phase 4 — Company Comparison

**Route:** `/ccai/compare`  
**APIs used:** `companies`, `company/<ticker>`, `observations`, `findings`

## Behaviour

1. User selects 2–4 CCAI-selectable tickers from the registry chips.  
2. UI loads company details and computes:
   - shared reporting years  
   - shared reporting bases  
3. When year + basis align, fetches a sample observation snapshot (default metric `revenue` for the latest shared year / first shared basis).  
4. Shows recent findings per company (corpus-tagged).  
5. States comparison size (n) and small-sample caution.

## Rules respected

| Rule | How |
|---|---|
| Align periods | Shared-year intersection only |
| Respect bases | Shared-basis intersection; warn if empty |
| Missing data visible | `missing` label; empty observation cells |
| No invented normalization | Raw API `analysis_value_pkr` only |
| Peer sample size | Explicit n in copy |
| No new detection | Read-only exploration |

This is a **research exploration** tool, not an investment recommendation surface.
