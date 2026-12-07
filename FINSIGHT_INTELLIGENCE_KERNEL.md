# FinSight Intelligence Kernel (Milestone 1)

**Status:** Implemented — Mid-2 SYS Trust → FindingEnvelope → Dossier  
**Does not integrate:** Causes, CCAI, Enterprise Fraud (explicitly `not_integrated`)

## 1. Architecture

```text
Mid-2 gold artefacts (unchanged)
        │
        ▼
adapters/mid2_sys_trust.py   ──► FindingEnvelope[]
        │
        ▼
dossier/assembler.py         ──► Financial Intelligence Dossier JSON
        │
        ├── GET /api/dossier/SYS
        └── GET /dossier  (Flask view)
```

Package root: `scripts/platform_kernel/`  
Company registry: `data/platform/company_registry.json`

## 2. Metric dictionary

Module: `metrics_dictionary.py`

Documents SYS Trust metrics used by Mid-2. **Not a second calculator.**

| metric_id | Mid-2 key | Formula (documented) |
|---|---|---|
| `gross_profit_margin` | GrossProfitMargin | GrossProfit / Revenue × 100 |
| `net_profit_margin` | NetProfitMargin | NetIncome / Revenue × 100 |
| `debt_to_equity_total_liabilities` | DebtToEquity | **TotalLiabilities / TotalEquity** |
| `current_ratio` | CurrentRatio | CurrentAssets / CurrentLiabilities |
| `revenue_growth` | RevenueGrowth | (FY2025−FY2024) / abs(FY2024) × 100 |
| `revenue`, `net_income` | Revenue, NetIncome | Source facts |

Zero-denominator and missing-value policies match Phase 1 corrections.

## 3. FindingEnvelope schema

Module: `finding_envelope.py` + `validation.py`

Required: `finding_id`, `finding_type`, `source_module`, `company_id`, `title`, `description`, `status`  
Optional: period, metric_id, values, unit, severity, confidence, evidence_references, methodology, limitations, score_regime, extras  

Finding types used in Milestone 1:

- `financial_trust_summary`
- `claim_verification`
- `financial_metric`
- `temporal_consistency` (only when Mid-2 `temporal_check.passed` is false)
- `restatement_difference`

Reserved (not emitted): `temporal_anomaly`, `peer_anomaly`, `transaction_anomaly`, `fraud_investigation_lead`

## 4. Company / period identity

`data/platform/company_registry.json` currently registers **SYS** with `SYS::FY2024` and `SYS::FY2025`.

Future companies: append registry entries with stable `company_id`; add adapters only when real outputs exist.

## 5. SYS adapter mapping

`adapters/mid2_sys_trust.py` reads:

- `FinSight Final iteration/data/metrics/SYS_metrics.json`
- `.../claims/SYS_FY2025_claims.json`
- `.../clean/SYS_cleaned.json`
- `.../verification/SYS_FY2025_verification.json`
- `.../verification/SYS_FY2025_independent_verification.json`
- `.../reference/SYS_independent_reference.json`
- report TXT (excerpt only)

| Mid-2 source | FindingEnvelope |
|---|---|
| Independent verification summary | `financial_trust_summary` + `score_regime=claim_support_mid2_independent` |
| Generation verification summary | `financial_trust_summary` + `score_regime=claim_support_mid2_generation` |
| `results[]` (prefer independent) | `claim_verification` (`status` mapped Supported→supported, …) |
| `results[].temporal_check` failed | `temporal_consistency` |
| `metrics_by_period` numeric rows | `financial_metric` (copied values) |
| Reference `cross_source_differences_vs_generation` | `restatement_difference` |

Does **not** recalculate ratios or re-verify claims.

## 6. Dossier structure

Assembler: `dossier/assembler.py`  
Builder: `dossier/service.py` → `build_sys_trust_dossier()`

Sections: company overview, financial trust assessment, verification findings, available metrics, temporal consistency (Trust claim checks only), cross-company (**empty / not_integrated**), key findings, methodology/evidence, limitations.

Module execution block field: `module_execution`  
States: `not_integrated` | `integrated_not_run` | `completed_with_findings` | `completed_no_findings`

## 7. API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/dossier/health` | Kernel health + Mid-2 artefact availability |
| GET | `/api/dossier/metrics` | Metric dictionary |
| GET | `/api/dossier/companies` | Registry + catalog |
| GET | `/api/dossier/SYS` | Full SYS Trust dossier JSON (`{"ok": true, "dossier": {...}}`) |
| GET | `/dossier` | Analyst HTML view |

Unknown companies → `404 unknown_company`. Missing Mid-2 artefacts → `503 analysis_unavailable`.

Example:

```bash
python app.py
curl http://127.0.0.1:5000/api/dossier/health
curl http://127.0.0.1:5000/api/dossier/SYS
# open http://127.0.0.1:5000/dossier
```

## 8. Test coverage

```bash
cd scripts
python -m unittest platform_kernel.tests.test_kernel -q
python -m unittest platform_kernel.tests.test_mid2_adapter -q
python -m unittest platform_kernel.tests.test_dossier -q
```

## 9. Known limitations

- SYS only.
- Causes / CCAI / Enterprise not connected.
- Dossier UI is a thin Flask page (not a redesign).
- Claim `source_document` absolute paths from Mid-2 claims JSON are **not** exposed in envelopes (evidence IDs + relative artefact paths only).
- No universal risk score.

## 10. Future adapters

Temporal (Causes) and Cross-Company (CCAI) should:

1. Emit FindingEnvelope with their `source_module` and reserved finding types.  
2. Pass envelopes into `assemble_dossier(..., module_statuses={...})`.  
3. Flip module state from `not_integrated` → `completed_*` only when real findings exist.  
4. Never invent peer/cause rows to fill empty sections.
