# Module Boundary Specification — Three Intelligence Lanes

**Status:** COMPLETE  
**Phase 1 rule:** Document boundaries; do not implement CCAI routes or change existing lane behaviour.

---

## 1. Lane responsibilities

### A. Report Trust Intelligence

| Owns | Must not |
| --- | --- |
| Financial report ingestion / extraction (Mid-1, Mid-2, root POC) | Consume Phase 13–19 anomaly findings as trust scores |
| Claim extraction & evidence-grounded verification | Reuse Enterprise transaction riskScore |
| Deterministic ratios / temporal claim checks (lane-local) | Modify CCAI research artefacts |
| Trust / support-rate presentation (Mid-2 SYS, POC trust_score) | Treat peer Z-scores as claim verification |

**Surfaces today:** Flask `/mid1`, `/mid2`, `/api/mid1/*`, `/api/mid2/*`; Enterprise Claims tab (SYS snapshot).

### B. Fraud & Transaction Intelligence

| Owns | Must not |
| --- | --- |
| Planted + ledger transaction analysis | Read/write Phase 13–19 CSVs |
| DBSCAN, graph, agents, compliance, Smart Audit | Reinterpret CCAI findings as transaction fraud |
| `/api/analyze` risk scoring (70/20/10) | Modify Report Trust Mid pipelines |
| Prisma Company / LedgerUpload / AnalysisRun | Treat PSX research tickers as ledger tenants |

**Surfaces today:** Enterprise `:3000`, `/api/analyze`, ledger & audit APIs.

### C. Cross-Company Financial Anomaly Intelligence (CCAI)

| Owns (future) | Must not |
| --- | --- |
| Read-only exploration of Phase 13–19 findings | Connect to `/api/analyze` |
| Peer / cross / historical anomaly presentation | Reuse transaction fraud score |
| Evidence & observation inspection | Overwrite research artefacts or regenerate findings |
| Research limitation disclosures | Auto-promote quarantined / shell / catalogue-only companies |
| Links to allowlisted source PDFs | Modify Enterprise transaction records or Report Trust calculations |
| Separate scoring vocabulary (“investigative signal”) | Claim confirmed fraud |

**Surfaces today:** Offline scripts + frozen data only. **Proposed (not implemented):** `/ccai`, `/api/ccai/*`.

---

## 2. Existing routes (must remain unaffected)

### Report Trust

- Flask routes listed in `repository_architecture_audit.md` §4.

### Fraud & Transaction

- Enterprise routes listed in `repository_architecture_audit.md` §5.
- Especially **`POST /api/analyze`** — planted/ledger only.

### Auth

- Simulated RBAC + ledger tokens unchanged.
- Flask Mid remains unauthenticated (existing behaviour).

---

## 3. Proposed CCAI routes (future only)

| Route | Intended purpose |
| --- | --- |
| `/ccai` | Research explorer UI |
| `/api/ccai/companies` | Registry facade read model |
| `/api/ccai/findings` | Filtered findings across corpora (tagged) |
| `/api/ccai/findings/<finding_id>` | Finding detail |
| `/api/ccai/evidence/<evidence_id>` | Evidence row / lineage |
| `/api/ccai/observations` | Observation inspection |
| `/api/ccai/coverage` | Coverage / readiness / limitations |

**Phase 1:** document only — **do not implement**.

---

## 4. Isolation checklist (verified baseline)

| Requirement | Status |
| --- | --- |
| CCAI will not connect to `/api/analyze` | Verified — no path exists; must not be added |
| CCAI will not reuse transaction fraud scoring | Verified — separate engines |
| CCAI will not modify Enterprise transaction records | Verified — no Prisma CCAI models; Phase 1 adds none |
| CCAI will not modify Report Trust calculations | Verified — no Mid code changes in Phase 1 |
| CCAI will not change existing navigation | Verified — no `/ccai` route added |
| Existing routes remain registered | Verified via route inventory |

---

## 5. Data ownership boundaries

| Data class | Owner lane | Mutability for CCAI |
| --- | --- | --- |
| `data/processed/phase13`–`phase19_*` | Research / CCAI source | **Read-only** |
| `data/processed/expanded/*` | Research | **Read-only** |
| `data/raw/**/*.pdf` | Research collection | **Read-only** |
| `data/ccai/derived/*` | CCAI | Writable derived only |
| Prisma DB | Fraud & Transaction | **No CCAI writes** |
| Mid-2 verification JSON | Report Trust | **No CCAI writes** |

---

## 6. Scoring vocabulary isolation

| Score family | Lane | Meaning |
| --- | --- | --- |
| Trust / claim support rate | Report Trust | Evidence-grounded claim verification |
| `riskScore` / Smart Audit levels | Fraud & Transaction | Transaction / ledger forensic risk |
| Peer Z / cross flags / hist extremes / severity heuristics | CCAI | Investigative anomaly signals — **not fraud proof** |

UI copy (future) must keep these labels distinct — see `enterprise/docs/TRUST_SCORES.md` pattern and `research_limitations_disclosure.md`.
