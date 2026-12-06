# CCAI Phase 1 Architecture — Read-Only Access & Integration Sequence

**Status:** COMPLETE for Phase 1 foundation  
**Phase 2+ APIs / UI:** NOT STARTED (await explicit approval)

---

## 1. Proposed future CCAI architecture

```mermaid
flowchart LR
  subgraph frozen [Frozen research artefacts - read only]
    P13[phase13 unified findings + evidence]
    P14[phase14 peer results]
    P15[stage_b observations]
    P16[readiness]
    P17[experimental findings]
    P18[lineage overlay]
    P19[evaluation overlays]
    PDF[data/raw PDFs]
  end

  subgraph ccai [CCAI owned]
    G[readonly_guard + registry_facade]
    D[data/ccai/derived]
    API["/api/ccai/* future"]
    UI["/ccai future"]
  end

  subgraph other [Other lanes - untouched]
    AN["/api/analyze"]
    MID[Flask Mid-1/2]
    PR[Prisma Company]
  end

  P13 --> G
  P14 --> G
  P15 --> G
  P16 --> G
  P17 --> G
  P18 --> G
  P19 --> G
  G --> D
  G --> API
  API --> UI
  PDF -->|allowlist only| API
  API -.->|no link| AN
  G -.->|no write| PR
  G -.->|no write| MID
```

---

## 2. Read-only research artefact guardrails

### Rules (mandatory)

1. Research artefacts are read-only.
2. CCAI cannot overwrite source CSV, JSON, PDF, or other research files.
3. CCAI cannot regenerate research findings.
4. CCAI cannot modify previous phase outputs.
5. CCAI cannot automatically promote quarantined companies.
6. CCAI cannot change peer-group eligibility.
7. CCAI cannot bypass research validation gates.
8. CCAI cannot silently substitute missing evidence.
9. CCAI cannot treat missing observations as zero.
10. CCAI cannot interpret experimental findings as confirmed fraud.

### Frozen path prefixes

- `data/processed/phase13/`
- `data/processed/phase14/`
- `data/processed/phase15_dataset_remediation/`
- `data/processed/phase16_readiness/`
- `data/processed/phase17_experimental_evaluation/`
- `data/processed/phase18_evidence_lineage/`
- `data/processed/phase19_research_evaluation/`
- `data/processed/expanded/`
- `data/processed/phase12b_reconciliation/`
- `data/raw/psx/`
- `data/raw/company_expansion/`
- `data/metadata/` (collection history — treat as read-only for CCAI)

### Mechanism (Phase 1)

Python package `scripts/ccai/`:

| Module | Role |
| --- | --- |
| `paths.py` | Absolute/relative constants for frozen + derived roots |
| `readonly_guard.py` | `assert_read_allowed`, `forbid_write`, open helpers |
| `registry_facade.py` | In-memory join of 20 / 34 / inventory with availability flags |

Any attempt to open a frozen path for write raises `ReadOnlyResearchArtefactError`.

---

## 3. Derived data location

**Only writable CCAI tree:** `data/ccai/derived/`

Examples for later phases (not created in Phase 1 beyond directory placeholder):

- `company_registry_v1.json`
- `pdf_allowlist_v1.json`
- query caches / materialized views

Never write derived outputs back into `data/processed/phase*`.

---

## 4. Integration sequence (approved after Phase 1)

| Step | Work | Depends on |
| ---: | --- | --- |
| 0 | Phase 1 docs + guardrails (**this phase**) | — |
| 1 | Materialize derived registry + allowlist | Step 0 |
| 2 | Implement read APIs `/api/ccai/*` | Step 1 |
| 3 | Implement `/ccai` UI with disclosures | Step 2 |
| 4 | PDF streaming via allowlist | Steps 1–2 |
| 5 | Optional explicit tenant↔ticker mapping | Product decision |

**Do not start Step 1+ without explicit approval.**

---

## 5. What Phase 1 intentionally omits

- CCAI frontend
- CCAI read APIs
- New anomaly detection / scoring
- Finding regeneration
- Prisma schema changes
- Navigation changes
- PDF viewer

---

## 6. Compatibility with existing lanes

| Existing surface | Phase 1 impact |
| --- | --- |
| Flask routes | None |
| `/api/analyze` | None |
| Prisma schema | None |
| Phase 13–19 files | None (hash-verified) |
| Enterprise navigation | None |
