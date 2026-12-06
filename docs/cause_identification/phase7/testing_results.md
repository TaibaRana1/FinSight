# Testing Results

## Phase 7 suite

`python -m unittest discover -s cause_identification/phase7/tests` → **9 OK**

Covers:

- 8-company overview and period summaries  
- ANOMALOUS/WATCH filters (25/47)  
- Detail bundles (explanation, contributions, relationships, impacts, evidence)  
- Insufficient-evidence preservation  
- Source-ref non-fabrication  
- Flask `/causes` + `/api/causes` end-to-end for all 8 tickers  
- Empty filter year → 0 rows  
- Company mismatch guard  
- Phase 1–6 fingerprint stability across freeze verify  

## Regressions

| Suite | Result |
|---|---|
| Cause ID Phase 1 | 25 OK |
| Cause ID Phase 2 | 21 OK |
| Cause ID Phase 3 | 10 OK |
| Cause ID Phase 4 | 13 OK |
| Cause ID Phase 5 | 28 OK |
| Cause ID Phase 6 | 20 OK |
| Cause ID Phase 7 | 9 OK |
| CCAI baseline | 81 OK |
