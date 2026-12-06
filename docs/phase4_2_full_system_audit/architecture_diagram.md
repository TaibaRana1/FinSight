# 1. Complete Architecture Diagram

## Logical three-lane platform

```mermaid
flowchart TB
  subgraph Users
    Demo[Supervisor / FYP demonstrator]
  end

  subgraph Flask["Flask host :5000 — app.py"]
    Mid1["Report Trust Mid-1<br/>/mid1 · /api/mid1/*"]
    Mid2["Report Trust Mid-2<br/>/mid2 · /api/mid2/*"]
    CCAI_UI["CCAI SPA<br/>/ccai"]
    CCAI_API["CCAI APIs<br/>/api/ccai/* GET"]
    Mid1 --- Mid1Src["finsight_mid1part/src"]
    Mid2 --- Mid2Gold["FinSight Final iteration/data"]
    Mid2 --- Mid2Act["mid2_web · mid2_actions"]
    CCAI_UI --- CCAI_API
    CCAI_API --- CcaiPkg["scripts/ccai/*"]
  end

  subgraph Next["Enterprise Next.js :3000"]
    EntUI["page.tsx forensic console"]
    Analyze["POST /api/analyze"]
    Ledger["/api/ledger/*"]
    Hist["AnalysisRun Prisma"]
    EntUI --> Analyze
    EntUI --> Ledger
    Analyze --> Engine["lib/finsight/engine/*"]
    Ledger --> Prisma[(SQLite Prisma)]
    Hist --> Prisma
  end

  subgraph Data["Research & operational data"]
    StageB["phase15 Stage B<br/>corrected_observations.csv"]
    P13_19["Frozen phase13–19 CSVs"]
    Derived["data/ccai/derived/*"]
    MidGold["SYS Mid-2 gold JSON/TXT"]
    Sample["Mid-1 sample/SEC/FinQA caches"]
    Planted["Enterprise planted txs/docs/graph"]
  end

  Demo --> Mid1
  Demo --> Mid2
  Demo --> CCAI_UI
  Demo --> EntUI
  Mid1Src --> Sample
  Mid2Act --> MidGold
  CcaiPkg --> P13_19
  CcaiPkg --> StageB
  CcaiPkg --> Derived
  Engine --> Planted
  Engine --> Prisma
```

## Process topology (demo machine)

| Process | Port | Entry | Evidence |
|---|---|---|---|
| Flask | `127.0.0.1:5000` | `python app.py` | `app.py`; netstat LISTENING |
| Next.js Enterprise | `:3000` | `enterprise` `next dev` | netstat LISTENING; homepage 200 |
| Shared DB | file SQLite | `enterprise/prisma` `DATABASE_URL` | `prisma/schema.prisma` |

## Isolation principle (verified)

- CCAI **reads** frozen research + derived indexes only (`scripts/ccai/readonly_guard.py`, `service_boundary.CcaiDataAccess`).
- CCAI does **not** import Mid pipelines or call `/api/analyze`.
- Enterprise has **no** `enterprise/src/app/api/ccai` tree (Phase 3/4 tests).
- Mid-1/Mid-2 and CCAI share a Flask process for convenience; lanes remain logically separate (UI copy + API namespaces).

## Cross-lane navigation (soft coupling)

| From | To | Mechanism |
|---|---|---|
| Mid-1/Mid-2 | CCAI | Same-origin `/ccai` link |
| Mid/CCAI | Enterprise | Optional `FINSIGHT_ENTERPRISE_ORIGIN` |
| Enterprise | CCAI | Optional `NEXT_PUBLIC_CCAI_ORIGIN` |
| Tenant ↔ PSX ticker | — | Empty `data/ccai/config/explicit_tenant_ticker_map.json` |
