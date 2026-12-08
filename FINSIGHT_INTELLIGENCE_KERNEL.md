# FinSight Intelligence Kernel

**Status:** Milestone 6 — End-to-end validated local demo (`DEMO_GUIDE.md`)  
**Modules integrated:** Mid-2 SYS Trust · Causes Tier A · CCAI peer anomalies · unified dossier (M4) · evaluation harness (M5)  
**Does not integrate:** Enterprise Fraud (explicitly `not_integrated`)

## 1. Architecture

```text
Mid-2 gold (SYS)     Causes freezes (Tier A)     CCAI Phase 14 (Tier A)
      │                        │                         │
      ▼                        ▼                         ▼
 mid2_sys_trust.py    cause_identification.py      ccai_peer.py
      │                        │                         │
      └────────────────────────┼─────────────────────────┘
                               ▼
                        FindingEnvelope[]
                               │
                    dossier/assembler.py
                               │
                    dossier/synthesis.py  (relationships, exec summary)
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
     /api/dossier/<id>   /reports/<type>   /dossier UI
```

Package: `scripts/platform_kernel/`  
Registry: `data/platform/company_registry.json` (SYS + Tier A)  
Schema: dossier `schema_version` = **4**

## 2. Finding types

| Type | Module | Meaning |
|---|---|---|
| Trust types | `mid2_trust` | Claim support / metrics / consistency |
| `temporal_anomaly` | `cause_identification` | Own-history ANOMALOUS/WATCH |
| `cause_identification` | `cause_identification` | Suggested explanation (not confirmed cause) |
| `peer_anomaly` | `ccai` | Phase 14 peer-relative unusualness |

## 3. Company lanes

| Company | Trust | Causes | CCAI peer |
|---|---|---|---|
| SYS | Yes (FY2025 curated gold) | `not_integrated` | `not_integrated` |
| Tier A (FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL) | Yes (Mid-2 `data/companies/<T>/FY2025` when artefacts exist) | Yes (frozen) | Yes (frozen Phase 14) |

**First complete triad (Trust + Causes + CCAI):** KOHC (and other Tier A with Mid-2 FY2025 bundles).

## 4. Dossier sections (M4)

Executive summary · Company/reporting context · Financial data reliability (Trust) · Historical behaviour (Causes) · Cross-company benchmarking (CCAI) · **Combined findings & relationships** · Key findings requiring attention · Evidence & methodology · Limitations

## 5. APIs

| Path | Purpose |
|---|---|
| `/api/dossier/health` | Milestone 4 health + module availability |
| `/api/dossier/<id>` | Consolidated dossier JSON (+ report catalogue) |
| `/api/dossier/<id>/reports` | Available report projections |
| `/api/dossier/<id>/reports/<type>` | `trust` · `temporal` · `cross_company` · `fraud` · `consolidated` |
| `/dossier?company=&period=&report=` | Analyst UI |

Independent research UIs remain at `/mid2`, `/causes`, `/ccai`.

## 6. Docs

- [`FINSIGHT_DOSSIER_SYNTHESIS.md`](FINSIGHT_DOSSIER_SYNTHESIS.md)
- [`FINSIGHT_CAUSES_INTEGRATION.md`](FINSIGHT_CAUSES_INTEGRATION.md)
- [`FINSIGHT_CCAI_INTEGRATION.md`](FINSIGHT_CCAI_INTEGRATION.md)
- [`docs/research_report/FinSight_Milestone5_Evaluation_Report.md`](docs/research_report/FinSight_Milestone5_Evaluation_Report.md)
- [`scripts/evaluation/README.md`](scripts/evaluation/README.md)

## 7. Known limitations

- No same-company Trust+CCAI peer overlap (SYS has no Phase 14 peer findings).
- Causes↔CCAI metric links use **related-family** maps (line items vs ratios), never exact equivalence for D/E definitions.
- No universal risk score; peer ≠ fraud; CCAI D/E ≠ Mid-2 D/E.
- Phase 17 experimental findings excluded from canonical dossier.
- No PDF export framework added; JSON + HTML dossier views are the supported formats.
