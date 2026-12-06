# CCAI Phase 2 Implementation Report

**Status:** COMPLETE (data integration layer only)  
**Phase 3 APIs / UI:** NOT STARTED — awaiting explicit approval

---

## 1. Objective achieved

Phase 2 connects frozen Phase 13–19 research artefacts to FinSight through a **read-only Python data-access layer** and **CCAI-owned derived indexes** under `data/ccai/derived/`.

No anomaly detection was rebuilt. No findings were regenerated. No HTTP `/api/ccai/*` or `/ccai` UI was added.

---

## 2. What was implemented

### Services (`scripts/ccai/`)

| Module | Role |
| --- | --- |
| `source_loader.py` | Read-only CSV/JSON load + hash helpers |
| `models.py` | Finding / Evidence / Observation DTOs |
| `findings_service.py` | Phase 13 / 14 / 17 corpora (kept separate) |
| `evidence_service.py` | Evidence joins + Phase 18 lineage links |
| `observations_service.py` | Phase 15 Stage B corrected observations |
| `coverage_service.py` | Coverage, exclusions, quarantines, limitation keys |
| `registry_service.py` | Facade enrichment + derived registry writer |
| `pdf_allowlist.py` | Allowlist build/validate (Phase 1 policy) |
| `generate_derived.py` | Deterministic derived artefact generator |
| `service_boundary.py` | `CcaiDataAccess` entrypoint for future Phase 3 APIs |

### Derived outputs

| File | Purpose |
| --- | --- |
| `data/ccai/derived/company_registry_v1.json` | Unified **read model** (not a merged authoritative table) |
| `data/ccai/derived/pdf_allowlist_v1.json` | Eligible PDF relative paths |
| `data/ccai/derived/corpus_index_v1.json` | Coverage + corpus counts |
| `data/ccai/derived/generation_manifest.json` | Source hashes + counts |
| `data/ccai/config/explicit_tenant_ticker_map.json` | Empty explicit tenant↔ticker map |

### Tests

- `scripts/ccai/test_phase1_guardrails.py` (regression)
- `scripts/ccai/test_phase2_data_layer.py` (new)

---

## 3. Integration point chosen

Safest boundary: **Python package only** (`CcaiDataAccess`).

- Not wired into Flask Report Trust (`app.py`).
- Not wired into Enterprise Next.js `/api/analyze`.
- No Prisma schema changes.
- Future Phase 3 HTTP handlers should call `CcaiDataAccess` exclusively.

---

## 4. Phase 1 verification

Phase 1 docs under `docs/ccai/phase1/` match the live tree. Existing `registry_facade.py` / `readonly_guard.py` were **reused**, not replaced.

---

## 5. Explicit non-goals (honoured)

- No `/ccai` frontend
- No `/api/ccai/*`
- No PDF streaming
- No finding regeneration / threshold changes
- No auto Enterprise↔ticker mapping
- No promotion of ADMM / PSO / quarantines
