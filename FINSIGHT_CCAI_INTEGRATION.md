# FinSight CCAI Integration (Milestone 3)

**Status:** Implemented — Phase 14 peer anomalies → FindingEnvelope → dossier Cross-Company section  
**Canonical source:** `data/processed/phase14/peer_anomaly_results.csv` (`is_anomaly=yes` only)  
**Excluded by default:** Phase 13 non-peer types, Phase 17 experimental overlays

## Architecture

```text
Phase 14 peer_anomaly_results.csv (frozen)
        │
        ▼
adapters/ccai_peer.py  →  peer_anomaly FindingEnvelope[]
        │
        ▼
dossier/assembler.py  →  sections.cross_company_findings
```

Independent CCAI browser (`/ccai`, `/api/ccai`) remains unchanged.

## FindingEnvelope mapping

| Phase 14 field | Envelope |
|---|---|
| `anomaly_id` | `finding_id` = `ccai::{anomaly_id}::peer_anomaly` |
| `company_id` | `company_id` |
| `financial_year` | `reporting_period` = `FY{year}` |
| `financial_metric` | namespaced `metric_id` |
| `observed_value` | `observed_value` |
| `peer_group_median` | `reference_value` |
| `detection_method` / `methods_flagged` | `methodology` + `extras` |
| `source_observation_ids` | evidence refs (or `evidence_available=false`) |
| peer stats, group, peers, basis | `extras` |

**Debt-to-equity:** `peer_debt_to_equity_interest_bearing_or_fallback` — not Mid-2 `debt_to_equity_total_liabilities`.

## Module states

| Case | State |
|---|---|
| Tier A with Phase 14 anomalies | `completed_with_findings` |
| Tier A lane, zero anomalies | `completed_no_findings` |
| SYS / non-lane | `not_integrated` |
| Artefacts missing | `integrated_not_run` |

## Limitations preserved

- Precomputed / frozen (not live peer engine).
- Missing OIDs → evidence unavailable.
- `peer_group_size < 3` → small-peer warning.
- Basis harmonization disclosed.
- Not fraud.

## Tests

```bash
cd scripts
python -m unittest platform_kernel.tests.test_ccai_adapter -q
```
