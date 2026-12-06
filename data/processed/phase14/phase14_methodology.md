# Phase 14 Methodology — Peer-Relative Detection Expansion

Generated (UTC): `2026-12-06T15:24:05Z`

## Objective

Increase companies evaluated by peer-relative anomaly detection beyond Phase 13's
14 cement/textile scorings, **without** mixing industries or fabricating data.

## What changed vs Phase 13

1. **Reporting-basis harmonization (grouping only)**  
   `separate` and `unconsolidated` map to peer key `standalone`.  
   `consolidated` remains isolated. Original basis retained in outputs via
   source ratio fields / notes. This unlocks cement issuers (notably DGKC, MLCF)
   previously stranded in unconsolidated cells of size &lt;4.

2. **Two statistical tracks**  
   - **Primary (n≥4):** identical Phase 7 Z / modified-Z / IQR thresholds.  
   - **Extended (n=3):** same statistics computed, but an anomaly claim requires
     **method agreement ≥ 2** because leave-one-out peers = 2 elevates false-positive risk.

3. **Canonical peer gate unchanged**  
   `participate_peer_relative=no` companies (KAPCO, SEARL, SYS, …) stay excluded.

## What did not change

- Industry boundaries (no cross-industry peers)
- No imputation
- Phase 13 outputs untouched
- UI / Enterprise untouched

## Limitations

- Fertilizer and refinery still cannot form n≥4 cells with the current 3-issuer panels.
- Extended n=3 results must be reported separately from primary n≥4 results.
- Thin ratio coverage still excludes some firm-years even for peer-eligible issuers.
