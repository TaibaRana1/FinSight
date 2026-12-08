# FinSight Unified Financial Intelligence Dossier (Milestone 4)

**Status:** Implemented — deterministic cross-module synthesis + consolidated report views  
**Schema:** dossier `schema_version` = 4

## Phase A audit (pre-change)

| Question | Finding |
|---|---|
| Company select | `/dossier` picker → `GET /api/dossier/<id>` |
| Module execution | Adapters load frozen/gold artefacts in-process; research not rerun |
| Assembler input | FindingEnvelope lists from Trust / Causes / CCAI adapters |
| Synthesis? | **No** (M1–M3 only sectioned concatenation) |
| Executive summary? | **Missing** |
| Evidence traceability | Per-finding refs present; no cross-module links |
| Honest module states | Yes (SYS Causes/CCAI `not_integrated`) |
| Individual + consolidated reports | Research UIs `/mid2`, `/causes`, `/ccai`; no kernel report projections |
| Analyst usefulness | Readable sections; key_findings in JSON but **not rendered**; no relationships |

## Architecture

```text
adapters (unchanged research)
        ↓ FindingEnvelope[]
dossier/service.py
        ↓
dossier/assembler.py ──► dossier/synthesis.py (relationships + exec summary + attention)
        ↓
sections (schema v4) + reports.py projections
        ↓
/api/dossier/<id>  ·  /api/dossier/<id>/reports/<report_id>  ·  /dossier UI
```

## Relationship methodology

Deterministic only (no LLM):

1. Same company + compatible period  
2. Exact-compatible metric map (reserved; Mid-2↔CCAI when both exist)  
3. Related-family Causes line-item ↔ CCAI ratio panel (**not equivalent**)  
4. Evidence incomplete / small peer group disclosures  
5. Explicit refusal to link Mid-2 TotalLiabilities/Equity with CCAI interest-bearing D/E  
6. Duplicate `finding_id` detection  

Never: unified risk score, causation claims, fraud claims, invented evidence.

## Report views

| report_id | Meaning |
|---|---|
| `trust` | Mid-2 Trust projection |
| `temporal` | Causes temporal + explanations |
| `cross_company` | CCAI peer anomalies (precomputed) |
| `fraud` | Explicitly unavailable / separate |
| `consolidated` | Full synthesised dossier |

## Acceptance examples

- **KOHC:** Trust + Causes + CCAI all `completed_with_findings` (first complete triad; Trust from Mid-2 FY2025 company artefacts; Causes/CCAI still frozen).  
- **SYS:** Trust only; Causes and CCAI remain `not_integrated` (no fabricated peer/temporal analyses).
