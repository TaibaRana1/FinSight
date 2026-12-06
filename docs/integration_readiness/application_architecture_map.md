# Application Architecture Map

**Audit only.** Based on repository inspection of `enterprise/`, `app.py`, `scripts/`, `data/processed/phase*`, and Prisma schema.

---

## 1. Three co-located systems

```mermaid
flowchart TB
  subgraph TrackA [A. CCAI Research Pipeline]
    PDF[data/raw PDFs]
    SCR[scripts/ extraction + detectors]
    ART[data/processed phase13-19 CSVs]
    PDF --> SCR --> ART
  end

  subgraph TrackB [B. Enterprise Forensic Console]
    UI[Next.js localhost:3000]
    API[app/api analyze ledger audit llm]
    ENG[engine orchestrator DBSCAN agents risk]
    DB[(Prisma SQLite/Postgres)]
    UI --> API --> ENG
    API --> DB
  end

  subgraph TrackC [C. Mid Flask / Mid-2 SYS]
    FL[Flask localhost:5000]
    M1[Mid-1 AAPL/MSFT/GOOGL]
    M2[Mid-2 SYS Final Iteration]
    FL --> M1
    FL --> M2
  end

  TrackA -.->|no runtime wiring found| TrackB
  TrackC -.->|Claims tab embeds SYS snapshot| TrackB
```

**Critical finding:** Track A (Phase 13–19) and Track B (Enterprise fraud/ledger) do **not** share datasets, APIs, or scoring at runtime. Track C Mid-2 SYS appears in Enterprise **Claims** via a static snapshot, not via CCAI artefacts.

---

## 2. Enterprise Next.js (Track B)

### Frontend navigation (`enterprise/src/app/page.tsx`)

Tabs/components observed:

| Tab / panel | Component | Function |
| --- | --- | --- |
| Overview | `overview.tsx` | Analysis summary |
| Claims | `claims.tsx` | Mid-2 SYS claim verification |
| Unstructured | `unstructured.tsx` | Document cues |
| Structured | `structured.tsx` | Transaction structured pipeline |
| Agents | `agents.tsx` | Multi-agent views |
| Compliance | `compliance.tsx` | Compliance framing |
| Ratios | `ratios.tsx` | Enterprise ratio monitoring |
| Smart Audit | `smartaudit.tsx` | Audit history / trends |
| Security | `security.tsx` | Simulated RBAC |
| Ledger upload | `ledgerUpload.tsx` | CSV/XLSX ingest |

### API endpoints (`enterprise/src/app/api/**/route.ts`)

| Route | Role |
| --- | --- |
| `POST /api/analyze` | Run analysis (`planted` demo graph or `ledger` transactions) |
| `/api/analysis-history` | Persisted Smart Audit history |
| `/api/audit` | Audit-related API |
| `/api/ledger/companies` | Create/list ledger tenant companies + tokens |
| `/api/ledger/uploads` | Persist encrypted ledger uploads |
| `/api/ledger/uploads/[uploadId]` | Fetch/delete upload |
| `/api/llm-context` | Optional LLM context |
| `/api` | Root API |

### Database (`enterprise/prisma/schema.prisma`)

| Model | Purpose |
| --- | --- |
| `Company` | Ledger **tenant** (name + tokenHash)—not PSX issuer registry |
| `LedgerUpload` | Encrypted transaction payloads |
| `LedgerAnalysisLink` | Links analysis runId ↔ upload |
| `AnalysisRun` | Risk score history for DEMO/LEDGER modes |

**No Prisma models** for peer findings, cross-statement rules, observation IDs, or PDF pages.

### Engines

Under `enterprise/src/lib/finsight/engine/`: orchestrator, DBSCAN, agents, risk (70/20/10 framing in UI comments), compliance, graph/crossval, ratios, security/RBAC (simulated).

Data modes (`analyze/route.ts`):

- `graphSource: "planted"` — demo/planted transactions (default).  
- `graphSource: "ledger"` — uploaded CSV/XLSX/JSON transactions (USD-oriented `Transaction` type).

---

## 3. Flask / Mid (Track C)

`app.py`:

| Route | Behaviour |
| --- | --- |
| `/` | Redirect → `/mid2` |
| `/mid1` | Mid-1 template; companies AAPL/MSFT/GOOGL |
| `/mid2` | Final Iteration SYS UI |

Optional Mid-1 LLM/SEC via env vars. Mid-2 actions in `mid2_actions.py` / `mid2_web.py` and `FinSight Final iteration/`.

---

## 4. Research detection scripts (Track A)

| Layer | Path |
| --- | --- |
| Extraction | `scripts/psx_extraction/` |
| Ratios | `scripts/prepare_phase6_canonical_datasets.py` |
| Peer / cross / hist | `scripts/peer_anomaly/`, `cross_statement/`, `phase13/` |
| Phase runners | `run_phase13` … `run_phase19` |
| Outputs | `data/processed/phase13` … `phase19_research_evaluation/` |

Consumed only by offline Python processes and documentation—not by Next.js APIs today.

---

## 5. How components relate today

| From | To | Relation |
| --- | --- | --- |
| PDFs → observations → Phase findings | Research CSVs | Direct pipeline |
| Enterprise UI → `/api/analyze` | Planted or ledger txs | Direct |
| Enterprise Claims → SYS snapshot | Mid-2 trust demo | Static embed |
| Enterprise ↔ Phase 13–19 | — | **None found** |
| Flask Mid-1 ↔ CCAI | — | **None** |
| Docs `docs/research_report/` | Human readers | Documents Track A |

---

## 6. Implications for integration

1. CCAI needs a **new API + UI surface** (or clearly labelled new Enterprise section)—cannot “turn on” by pointing existing fraud tabs at CSVs.  
2. Prisma schema must gain CCAI-specific models **or** stay file-backed with a read API—do not overload `Company` / `AnalysisRun` risk fields with peer Z-scores.  
3. Flask Mid-2 and Enterprise Claims remain **Report Trust / SYS** lane; keep separate from CCAI navigation.
