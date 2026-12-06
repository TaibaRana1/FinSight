# Recommended Integration Roadmap

Prioritized plan to integrate CCAI research outputs into the application while keeping Report Trust, Fraud/Transaction, and Cross-Company Anomaly Intelligence distinct.

**Constraints carried forward:** do not mutate Phase 13–19 artefacts; do not overload Enterprise fraud scoring; do not treat metadata-20 as the research universe.

---

## Priority 0 — Guardrails (before code)

1. Adopt the three-lane product language in UI copy and docs (see main readiness report).  
2. Freeze “source of truth” map: readiness CSV + Stage B observations + phase finding files.  
3. Decide PDF strategy for demos (local `data/raw` allowlist vs path-only evidence).

---

## Priority 1 — Authoritative registry facade (no dataset rewrite)

| Task | Deliverable |
| --- | --- |
| Build read-only registry JSON/API from inventory + eligibility + PDF flags | `GET /api/ccai/companies` |
| Encode ADMM=`shell_only`, PSO=`catalogue_only_pdf` (not in analytic 34) | Explicit badges |
| Deprecate app use of `metadata/companies.csv` as universe | Docs + code comments only |

**Depends on:** nothing destructive.  
**Does not modify:** expanded companies or Phase CSVs.

---

## Priority 2 — Read API over existing CSVs

| Task | Deliverable |
| --- | --- |
| Finding list/detail adapters (corpus-tagged) | `/api/ccai/findings` |
| Phase 18 evidence merge for Phase 17 peers | In-memory join only |
| Observation + relationship endpoints | `/observations`, `/relationships` |
| Eligibility + limitations endpoints | Meta routes |
| Health check with artefact presence | `/api/ccai/health` |

**Consumes directly:** Phase 13/14/17/18/19 files listed in `ccai_api_requirements.md`.

---

## Priority 3 — Dedicated CCAI UI

| Task | Deliverable |
| --- | --- |
| New route group `/ccai` (or clearly separated Enterprise section) | Company list, findings browser, company-year view |
| Evidence drawer with PDF page + disclaimer | Path/page always; file stream if present |
| Limitations banner + `fraud_claim: none` | Every findings view |
| Related findings panel | From Phase 19 pairs; preserve both IDs |

**Do not:** embed CCAI into Structured/DBSCAN or Smart Audit risk charts.

---

## Priority 4 — Hard separation from fraud module

| Task | Deliverable |
| --- | --- |
| Navigation IA: Trust \| Fraud/Ledger \| CCAI | Distinct menus |
| No shared `riskScore` field between lanes | Separate DTOs |
| Claims/SYS remains Trust lane | Unchanged module |
| QA checklist: no Phase finding in `/api/analyze` response | Automated test |

---

## Priority 5 — Optional hardening

| Task | Notes |
| --- | --- |
| Read-only DB mirror of findings | Copy from CSV; never reverse-sync mutations to Phase dirs |
| Sample visual PDF verification workflow | Human protocol; not auto-claim |
| Expert-review labels subset | Enables future metrics; still separate from fraud F1 claims |
| R5 UI warning | “CapEx–assets proxy only” |

---

## Priority 6 — Explicit non-goals (near term)

- Replacing Enterprise planted/ledger fraud demo.  
- Auto-promoting PSO into analytic universe.  
- Fabricating ADMM observations.  
- Computing precision/recall without labels.  
- Renaming existing fraud UI.

---

## Suggested milestone order (FYP-realistic)

| Milestone | Outcome |
| --- | --- |
| M1 | Registry + findings API + minimal CCAI page (canonical Phase 13 only) |
| M2 | Evidence drawer + PDF allowlist streaming |
| M3 | Phase 17/18 overlay + relationships + eligibility badges |
| M4 | Polish disclaimers, health checks, demo script for examiners |

---

## Success criteria

1. Examiner can open a CCAI finding and see observation IDs + PDF page refs.  
2. Enterprise fraud demo still runs planted/ledger unchanged.  
3. Mid-2/Claims SYS path unchanged.  
4. Company counts shown in UI match layer-tagged registry (20 vs 34 never silently swapped).  
5. No write operations against `data/processed/phase13`–`phase19`.
