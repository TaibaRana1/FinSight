# FinSight — Post-Research Documentation Integration Readiness Audit

**Mode:** Audit only (no application code, research dataset, Phase 13–19, or SYS reference changes).  
**Inputs:** Repository inspection + `docs/research_report/`  
**Outputs:** This folder’s six deliverables.

---

## Executive summary

FinSight today hosts **three distinct product lanes** in one repository:

| Lane | Name | Primary artefacts | App surface today |
| --- | --- | --- | --- |
| **A** | Report Trust Intelligence | Mid-2 SYS pipeline; Enterprise Claims snapshot | Flask `/mid2`, Enterprise Claims |
| **B** | Fraud and Transaction Anomaly Intelligence | Planted demo + ledger uploads; DBSCAN/agents/risk | Enterprise tabs + `/api/analyze` |
| **C** | Cross-Company Financial Anomaly Intelligence | Phase 13–19 CSVs; PSX observations | **Offline only** (no dedicated UI/API) |

Lane C is research-complete enough for a **read-only application integration**, but **not yet wired**. Enterprise fraud APIs do not consume Phase findings. Company catalogues disagree by **layer** (collection 20 vs research 34 vs PDF membership with PSO/ADMM asymmetries)—reconcile via a **facade registry**, not by rewriting frozen research files.

---

## 1. Company catalogue reconciliation (findings)

Detail: `company_registry_reconciliation.md`.

| Catalogue | Count | Meaning |
| --- | ---: | --- |
| `data/metadata/companies.csv` / `company_catalog.json` | **20** | Cement+textile collection pilot |
| `expanded/companies.csv` / Stage B inventory / readiness | **34** | Locked research universe (includes ADMM shell, excludes PSO) |
| `data/raw` PDF tickers | **34** | Includes **PSO**, excludes **ADMM** |

- **ADMM:** inventory shell, 0 observations, all detectors blocked.  
- **PSO:** PDFs on disk; catalogue-only; not merged into analytic 34 (revenue/P&L gate).  
- **Enterprise Prisma `Company`:** ledger tenants—unrelated to PSX tickers.  
- **Flask Mid-1:** AAPL/MSFT/GOOGL only.

**Recommendation:** authoritative **registry facade** with layer flags; leave Phase datasets immutable.

---

## 2. Application architecture (findings)

Detail: `application_architecture_map.md`.

```mermaid
flowchart LR
  CCAI[Phase 13-19 CSVs] -.->|not connected| ENT[Enterprise /api/analyze]
  SYS[Mid-2 SYS] --> CLAIMS[Enterprise Claims]
  LEDGER[Ledger / planted txs] --> ENT
  CCAI -.->|proposed| CCAIAPI[/api/ccai/*]
  CCAIAPI --> CCAIUI[/ccai UI]
```

Research scripts write CSVs under `data/processed/phase*/`. Enterprise uses Prisma for ledger encryption and analysis history. No shared schema for CCAI findings exists today.

---

## 3. CCAI integration readiness (findings)

Detail: `ccai_api_requirements.md`.

**Ready to consume (read-only):** unified findings, evidence, peer/cross/hist detail CSVs, Phase 14 peer results, Phase 17+18 evidence merge, Phase 19 relationships/quality, Stage B observations, eligibility CSV.

**Needs adapters:** unified DTO, company-year rollups, corpus tags, PDF streaming allowlist, disclaimer fields.

**Must not:** call `/api/analyze` for CCAI; mutate Phase dirs; map peer Z-scores into Enterprise `riskScore`.

---

## 4. Existing fraud interface (findings)

Detail: `existing_fraud_module_audit.md`.

- Operates on **planted** or **ledger transaction** graphs (USD vendor/payment-like rows).  
- Optional Claims path uses **SYS Mid-2** snapshot.  
- **Zero** Phase 13–19 coupling found.  
- Misrepresentation risks: unqualified “fraud detection”, simulated RBAC, conflating risk scores with CCAI anomalies.  
- **Do not rename/modify** this module; integrate CCAI additively.

---

## 5. Proposed architecture — three distinct functions

### A. Report Trust Intelligence

- **Question:** Are claims in a (SYS) report supported by extracted figures / verification logic?  
- **Data:** Mid-2 Final Iteration bundles; Enterprise Claims snapshot.  
- **Scores:** Claim support / Mid-2 trust regimes (not peer Z; not ledger risk).  
- **UI:** `/mid2`, Enterprise Claims.

### B. Fraud and Transaction Anomaly Intelligence

- **Question:** Do transaction/document patterns look anomalous in demo or uploaded ledgers?  
- **Data:** Planted graphs or ledger uploads.  
- **Scores:** Enterprise riskScore / DBSCAN noise / agent findings.  
- **UI:** Existing Enterprise fraud tabs; `/api/analyze`.

### C. Cross-Company Financial Anomaly Intelligence

- **Question:** Which issuer-year financial indicators are statistically unusual vs peers, inconsistent across statements, or extreme historically—and what PDF evidence supports that?  
- **Data:** Stage B observations + Phase 13–19 findings (immutable).  
- **Scores:** Method flags, heuristic cross severity, Phase 19 quality labels—**explicitly not fraud probability**.  
- **UI (proposed):** `/ccai` + `/api/ccai/*`.

### Coexistence rules

1. **Separate navigation** and route prefixes.  
2. **Separate DTOs and score names** (never reuse `riskScore` for peer anomalies).  
3. **Separate company identity** (PSX registry vs ledger tenant vs Mid-1 US tickers).  
4. **Separate claims language** on every screen.  
5. **Shared branding only**—not shared datasets.

---

## 6. Deliverable index

| File | Contents |
| --- | --- |
| `integration_readiness_report.md` | This overview |
| `company_registry_reconciliation.md` | 20 vs 34, PSO, ADMM, module catalogue use |
| `application_architecture_map.md` | Enterprise / Flask / research map |
| `ccai_api_requirements.md` | Direct CSV use vs adapters; API sketch |
| `existing_fraud_module_audit.md` | Fraud UI audit |
| `recommended_integration_roadmap.md` | Prioritized milestones M1–M4 |

---

## 7. Prioritized implementation roadmap (summary)

1. **P0 Guardrails** — three-lane language; SoT map; PDF strategy.  
2. **P1 Registry facade** — layer-tagged companies API (no dataset rewrite).  
3. **P2 Read API** — findings/evidence/relationships/eligibility over CSVs.  
4. **P3 CCAI UI** — `/ccai` investigation views + disclaimers.  
5. **P4 Isolation QA** — ensure fraud module unchanged; no score bleed.  
6. **P5 Optional** — read-only DB mirror; visual PDF sampling; R5 warnings.

Full detail: `recommended_integration_roadmap.md`.

---

## 8. Readiness verdict

| Question | Verdict |
| --- | --- |
| Can CCAI be integrated without rewriting research artefacts? | **Yes** (read APIs + UI) |
| Is Enterprise fraud UI a drop-in host for Phase findings? | **No** |
| Are company catalogues blocking integration? | **Only if conflated**—fix with facade |
| Safe next engineering step | Implement `/api/ccai` + `/ccai` against frozen CSVs |

**Integration readiness:** **READY FOR DESIGN/IMPLEMENTATION OF A NEW CCAI LANE**, not ready to “flip a switch” on the existing fraud interface.
