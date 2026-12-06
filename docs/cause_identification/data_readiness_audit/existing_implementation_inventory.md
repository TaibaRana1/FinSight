# 7. Existing Implementation Inventory

## Already implemented (reuse carefully)

| Capability | Where | Reuse for cause-ID? |
|---|---|---|
| YoY / growth metrics (Mid) | `finsight_mid1part/src/metrics.py` `revenue_growth` | Pattern only — US Mid-1 store, not PSX Stage B |
| Mid-2 dual-basis ratios | `FinSight Final iteration/data_processing/metrics.py` | SYS-only; not general PSX cause engine |
| Historical YoY anomaly detection | `scripts/phase13/historical.py` | Offline research; **frozen** — do not regenerate; may **read** outputs |
| Cross-statement YoY rules | `scripts/cross_statement/rules.py`, `phase13/cross.py` | Relationship flags, not additive contribution shares |
| Indicator “attribution” tables | `scripts/phase13/attribution.py` → `data/processed/phase13/indicator_attribution.csv` | **Finding→primary metric mapping**, peer/historical/cross — **NOT** a multi-line P&L/CF contribution bridge |
| Template explanations | `scripts/evidence_explanations/explain_templates.py` | Style of cautious language; “investigation areas not established causes” |
| Stage B observation access | `scripts/ccai/observations_service.py`, `/api/ccai/observations` | **YES — primary data API** |
| Value semantics (null vs CMP) | Phase 4.1 `routes._observation_value_semantics` | **YES** |
| PDF allowlist / refs | CCAI evidence + Stage B columns (**122** allowlisted files on disk) | **YES for citations** |
| Company registry / basis years | CCAI companies API | **YES for eligibility gates** |

## Not implemented (must build for this feature)

| Capability | Status |
|---|---|
| Additive YoY contribution / waterfall for Δprofit or ΔOCF | **Missing** |
| Ranked “top contributing statement items” with % of total change | **Missing** |
| Working-capital bridge (ΔAR + ΔInv − ΔAP …) | **Missing** (and AP unavailable) |
| Receivables/inventory days drivers as first-class cause objects | **Missing** as product feature (metrics exist) |
| Cash-flow reconciliation narrative engine | **Missing** (OCF/ICF/FCF values exist) |
| Cross-statement cause graph UI | **Missing** |
| Evidence-grounded cause cards tied to bridges | **Missing** |

## Do not duplicate

- CCAI anomaly detectors / Phase 13–17 regeneration  
- Enterprise DBSCAN/agents (ledger domain, not PSX statements)  
- Mid-1/Mid-2 claim verifiers as cause engines  

## Reuse principle

**Data plane:** Stage B via CCAI services.  
**Analytics plane:** new `cause_identification` module (bridge math + explanation templates).  
**Optional link:** attach bridges to existing CCAI findings when same company/year/basis, without claiming the finding “proves” the cause.
