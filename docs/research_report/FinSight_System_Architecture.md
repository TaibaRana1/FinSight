# FinSight System Architecture

## 1. Repository reality: multiple tracks

Inspection of the repository shows **three co-located tracks**. They share a brand name but are **not** a single integrated monolith.

| Track | Location | Purpose | Port / runtime |
| --- | --- | --- | --- |
| **A. PSX research pipeline (CCAI)** | `scripts/`, `data/processed/phase*/` | Cross-company anomaly intelligence on annual reports | Offline Python batch |
| **B. Enterprise forensic console** | `enterprise/` (Next.js + Prisma) | Ledger upload, agents, ratios, claims, smart audit | `localhost:3000` |
| **C. Mid-1 / Mid-2 demo** | `app.py`, `finsight_mid1part/`, `FinSight Final iteration/` | Flask bridge + SYS claim verification | `localhost:5000` (optional) |

**Authoritative documentation for Track A research claims is the Phase 13–19 artefact tree.**  
Enterprise APIs (`/api/analyze`, ledger routes) operate on **transaction/ledger** graphs and SYS snapshots—they were **not** observed to load Phase 13–19 finding CSVs.

---

## 2. Technology stack (actually present)

### Track A — Research

- Python 3 scripts under `scripts/`
- CSV/JSON artefacts under `data/processed/`
- PDF parsing: PyMuPDF / pdfplumber (via extraction modules)
- Pytest modules: `scripts/phase13/test_phase13.py`, `phase14`, `phase15`, `phase18`, `phase19`

### Track B — Enterprise

- Next.js (App Router), React, TypeScript
- Tailwind / shadcn-style UI components
- Prisma + local DB (see `enterprise/prisma`, `DEPLOYMENT.md`)
- APIs under `enterprise/src/app/api/`
- Optional LLM context route (`/api/llm-context`) — not required for core demo

### Track C — Mid demos

- Flask (`app.py`, templates, static)
- Mid-2 Python pipeline under `FinSight Final iteration/`
- Optional Anthropic Mid-1 extras

---

## 3. Track A architecture diagram

```mermaid
flowchart TD
  PDF[Annual PDFs data/raw] --> EXT[psx_extraction]
  EXT --> OBS0[Expanded observations]
  OBS0 --> P15[Phase 15 Stage B remediation]
  P15 --> OBS[Corrected observations]
  OBS --> DER[Ratio + temporal derivation]
  DER --> PEER[Peer detector]
  DER --> CROSS[Cross-statement R1-R6]
  DER --> HIST[Historical YoY]
  ELIG[Canonical eligibility gates] --> PEER
  ELIG --> CROSS
  ELIG --> HIST
  PEER --> P13[Phase 13 unified findings + evidence]
  CROSS --> P13
  HIST --> P13
  PEER --> P14[Phase 14 peer expansion]
  P15 --> P16[Phase 16 readiness]
  P16 --> P17[Phase 17 experimental overlay ILP/LUCK]
  P17 --> P18[Phase 18 evidence lineage]
  P13 --> P19[Phase 19 research evaluation]
  P14 --> P19
  P17 --> P19
  P18 --> P19
```

---

## 4. Evidence lineage diagram

```mermaid
flowchart LR
  PDF2[PDF page] --> OBS2[observation_id + page]
  OBS2 --> RATIO[Derived ratio]
  RATIO --> HARM[Optional standalone harmonization for peer key]
  HARM --> DET[Detector finding]
  DET --> PROV[provenance_for_ratio]
  PROV -->|uses reporting_basis_original after Phase 18| OBS2
  DET --> EXPL[Template explanation]
```

---

## 5. Detector workflow (peer)

```mermaid
sequenceDiagram
  participant R as Ratio rows
  participant B as Basis annotate
  participant G as build_peer_groups
  participant S as LOO stats + score
  participant P as provenance_for_ratio
  R->>B: reporting_basis_original preserved
  B->>G: harmonized standalone key
  G->>S: members with values
  S->>P: member + obs_index
  P-->>S: observation IDs + PDF pages
  S-->>S: anomaly_id + explanation
```

---

## 6. Enterprise UI (Track B) — implemented screens

From `enterprise/src/app/page.tsx` tab wiring:

| Screen / tab | Component | Role | Link to Track A research CSVs |
| --- | --- | --- | --- |
| Overview | `overview.tsx` | Dashboard summary | **Not integrated** |
| Claims | `claims.tsx` | Mid-2 SYS claim verification snapshot | SYS track, not PSX CCAI |
| Unstructured | `unstructured.tsx` | Unstructured document path | Separate |
| Structured | `structured.tsx` | Structured pipeline | Separate |
| Agents | `agents.tsx` | Multi-agent views | Separate |
| Compliance | `compliance.tsx` | Compliance framing | Separate |
| Ratios | `ratios.tsx` | Ratio monitoring | Enterprise engine ratios ≠ Phase 6 PSX ratios store |
| Smart Audit | `smartaudit.tsx` | Smart audit mode | Separate |
| Security | `security.tsx` | Simulated RBAC/security | Simulated roles (see DEPLOYMENT.md) |
| Ledger upload | `ledgerUpload.tsx` | CSV/XLSX ledger ingest | Prisma persistence optional |

**Status:** Enterprise UI is **fully implemented as a forensic/ledger demo**, but **PSX Phase 13–19 research findings have no dedicated integrated UI** in this repository (status: planned/not implemented for Track A visualization).

---

## 7. Flask Mid UI (Track C)

- `/` → Mid-2 Final Iteration bridge
- `/mid1` optional Mid-1 evaluation
- Trust scores **not interchangeable** across Mid-1 weighted deduction, Mid-2 claim support, and Enterprise risk (documented in README / `enterprise/docs/TRUST_SCORES.md` if present)

---

## 8. Storage

| Store | Contents |
| --- | --- |
| `data/raw/` | PDFs (local) |
| `data/processed/**` | Research CSVs/JSON (canonical research results) |
| `enterprise` Prisma DB | Ledger uploads / app state |
| `.data/` | Private ledger data (gitignored patterns) |

---

## 9. Testing surfaces

| Layer | Examples |
| --- | --- |
| Research unit/phase tests | `scripts/phase13|14|15|18|19/test_*.py` |
| Root Mid tests | `test_pipeline.py`, `finsight_mid1part/tests/` |
| Mid-2 | `FinSight Final iteration/tests/` |
| Enterprise | `enterprise` `npm run test:ci` script suite |

Passing tests establish **software reproducibility**, not accounting ground truth.

---

## 10. Deployment posture

Documented in `DEPLOYMENT.md`: local FYP demonstration, not a hardened multi-tenant production service. Simulated RBAC is not real authentication.
