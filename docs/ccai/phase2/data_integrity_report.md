# Data Integrity Report

**Status:** COMPLETE

---

## 1. Write protection

`readonly_guard.py` rejects writes under frozen prefixes (Phase 13–19, expanded, metadata, raw PDFs). CCAI writes are permitted **only** under `data/ccai/derived/`.

---

## 2. Frozen artefact hashes (unchanged through Phase 2)

Verified against Phase 1 `EXPECTED_SHA256` after implementation and tests:

| Artefact | Status |
| --- | --- |
| `phase13/unified_findings.csv` | unchanged |
| `phase13/finding_evidence.csv` | unchanged |
| `phase14/peer_anomaly_results.csv` | unchanged |
| `phase15_.../corrected_observations.csv` | unchanged |
| `phase16_readiness/company_readiness.csv` | unchanged |
| `phase17_.../new_findings.csv` | unchanged |
| `phase18_.../remediated_findings.csv` | unchanged |
| `phase19_.../finding_relationships.csv` | unchanged |
| `expanded/companies.csv` | unchanged |
| `metadata/companies.csv` | unchanged |
| `company_inventory_authoritative.csv` | unchanged |
| `enterprise/prisma/schema.prisma` | unchanged |

Generator refuses to emit derived files if any of these hashes drift.

---

## 3. Application isolation

| Surface | Phase 2 impact |
| --- | --- |
| Flask routes | None added; Mid routes still registered |
| `/api/analyze` | File present; no CCAI wiring |
| `/api/ccai/*` | **Not created** |
| Prisma models/records | Schema hash unchanged; no migrations |
| Report Trust engines | Untouched |
| Finding regeneration | Not executed |

---

## 4. Semantic integrity

1. Original research files unchanged  
2. Derived outputs only under `data/ccai/derived/` (+ empty config map under `data/ccai/config/`)  
3. No finding regeneration  
4. No anomaly recalculation  
5. No threshold modification  
6. No automatic company promotion  
7. No silent source-value correction  
8. Phase 13/14/17 kept as separate corpora  
9. Original finding IDs preserved  
10. Missing/inconsistent relationships reported via `missing_fields` / empty evidence lists  

---

## 5. Git observation

Phase 2 adds untracked `scripts/ccai/`, `docs/ccai/`, `data/ccai/`. No Phase 13–19 paths appear as modified.
