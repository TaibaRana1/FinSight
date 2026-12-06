# 8. Existing Functionality Inventory

Canonical copy of the reuse audit. See also [existing_implementation_inventory.md](./existing_implementation_inventory.md).

## Search results (codebase)

| Capability | Status | Path / symbol | Input → Output | Reuse? | Modify? |
|---|---|---|---|---|---|
| YoY financial change (Mid) | Implemented (US Mid store) | `finsight_mid1part/src/metrics.py` `revenue_growth` | cleaned metrics → growth fields | Pattern only | No — wrap idea for Stage B |
| Trend / historical anomaly | Research offline | `scripts/phase13/historical.py` | observations → anomaly flags | Read outputs only | **Do not regenerate** |
| Ratio calculations | Implemented | `FinSight Final iteration/data_processing/metrics.py` `calculate_metrics` / `run_metrics` | cleaned dict → ratios | Optional for ratio deltas | No duplication |
| Revenue / expense analysis | Partial Mid extract | `data_ingestion/pdf_statements.py` `extract_pl_fields` | PDF → PL fields | Upload path later | No for Stage B |
| Working capital analysis | Not as product bridge | Cross-statement research scripts | — | Flags only | New WC bridge without AP |
| Receivables / inventory analysis | Values in Stage B | observations + prior cross rules | — | Values yes; cause objects new | — |
| Debt / finance-cost analysis | Values in Stage B | `finance_cost`, borrowings metrics | — | Yes as series | New pairing logic |
| Cash flow analysis | Values in Stage B | OCF/ICF/FCF metrics | — | Yes | New ΔOCF investigation |
| Cash flow reconciliation | Not implemented as engine | — | — | No | New (v2+) |
| Cross-statement relationships | Research | `scripts/cross_statement/rules.py`, `scripts/phase13/cross.py` | finding rules | Pattern | Do not mutate Phase 13 |
| Financial anomaly detection | CCAI corpora | Phase 13/14/17 findings + APIs | — | Optional context | **Frozen** |
| Evidence-grounded explanations | Research templates | `scripts/evidence_explanations/explain_templates.py` | finding → text | Tone/schema | New cause templates |
| Report claim verification | Report Trust | `initial_verification/verify.py` `verify_claim`; Mid-2 external audit | claims/PDF → verdict | Upload/verify gate | Keep separate from bridges |
| Stage B observation access | Implemented | `scripts/ccai/observations_service.py`, `/api/ccai/observations` | query → obs | **Primary** | Additive only |
| Value semantics (null vs CMP) | Phase 4.1 | CCAI routes helpers | obs → semantics | **Yes** | Do not weaken |
| PDF page refs | Stage B columns + allowlist | `data/ccai/phase11/pdf_access_allowlist_v1.json` (122) | — | **Yes** | — |
| Phase 13 indicator attribution | Implemented research | `scripts/phase13/attribution.py` → `indicator_attribution.csv` | finding→metric map | **Not** contribution % | Do not repurpose as waterfall |
| User statement upload | Mid-2 Streamlit only | `external_audit/pipeline.py`, `streamlit_app.py` | PDF bytes → audit | Later bridge | Not CCAI Flask yet |
| Enterprise fraud analyze | Implemented | `enterprise/src/app/api/analyze/route.ts` | ledger | **No** for this feature | Untouched |

## Net

Build a **new** Cause Engine on Stage B. Reuse observation/PDF/semantics/registry. Do not duplicate Mid ratios, Enterprise agents, or CCAI detectors.
