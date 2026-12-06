# Existing Fraud Module Audit (Enterprise)

**Rule:** Document only. Do not rename or modify the Enterprise fraud interface.

---

## 1. What it currently does

Enterprise (`enterprise/`) is a **Next.js forensic console** described in-code as a dual-pipeline multi-agent financial fraud detection demo (`page.tsx` header comment). Observed capabilities:

| Capability | Implementation locus |
| --- | --- |
| Planted demo analysis | `/api/analyze` with `graphSource: "planted"` |
| Ledger upload analysis | CSV/XLSX/JSON → transactions → `/api/analyze` `graphSource: "ledger"` |
| DBSCAN-style clustering / noise | `engine/dbscan.ts` |
| Multi-agent views | `engine/agents.ts`, `components/finsight/agents.tsx` |
| Risk scoring display | `engine/risk.ts`, history in Prisma `AnalysisRun` |
| Unstructured document cues | unstructured pipeline types + tab |
| Compliance framing | `compliance.tsx` / engine |
| Ratio monitoring (Enterprise) | `ratios.tsx` / `engine/ratios.ts` |
| Smart Audit history | `analysis-history.ts` + `/api/analysis-history` |
| Simulated RBAC | `security.ts` / `rbac.ts` — client-chosen role string |
| Claims / SYS verification | `claims.tsx` + `data/sys.ts` Mid-2 snapshot |
| Optional LLM context | `/api/llm-context` |

---

## 2. Backend endpoints used

| Endpoint | Fraud-module use |
| --- | --- |
| `POST /api/analyze` | Primary analysis run |
| `/api/analysis-history` | Trend / Smart Audit persistence |
| `/api/ledger/companies` | Tenant + API token for ledger mode |
| `/api/ledger/uploads` (+ `[uploadId]`) | Encrypted ledger storage |
| `/api/audit` | Audit API |
| `/api/llm-context` | Optional contextual LLM |
| `/api` | Root |

Analysis path loads **planted demo graphs** or **ledger transactions**, not PSX annual-statement observation CSVs.

---

## 3. Data character

| Mode | Data type | Real PSX statements? |
| --- | --- | --- |
| Planted | Synthetic / demo transactions & docs | **No** |
| Ledger | User-uploaded journal/payment-like rows (`Transaction`: vendor, amount USD, timing) | **No** (unless user happens to upload such a file—not the CCAI schema) |
| Claims / SYS | Mid-2 Systems Limited financial claim verification snapshot | Separate Mid-2 track; **not** Phase 13–19 multi-company CCAI |

---

## 4. Connection to Phase 13–19

| Check | Result |
| --- | --- |
| Imports of `phase13` / `phase17` / `unified_findings` in `enterprise/src` | **None found** |
| Prisma models for peer/cross/hist findings | **None** |
| Shared scoring constants with `peer_anomaly/statistics.py` | **No** |
| Company registry = expanded 34 | **No** (Prisma tenant `Company`) |

**Conclusion:** Enterprise fraud interface has **no runtime connection** to Phase 13–19 research outputs.

---

## 5. Labels / claims that could misrepresent functionality

| Label / UX risk | Why problematic |
| --- | --- |
| “Fraud detection” as absolute product title without mode qualifiers | Planted mode is demonstration; not validated PSX fraud detection |
| Risk score / risk level on Smart Audit | Heuristic/demo scoring—not CCAI peer Z-scores; not calibrated fraud probability |
| Simulated roles (admin/analyst/auditor) | Not real authentication (`DEPLOYMENT.md` honesty applies) |
| SEC/GAAP/SOX compliance tab framing | Framing vs audited regulatory engine—must not imply certified compliance product |
| Conflating Claims/SYS trust with CCAI anomalies | Different datasets and questions |
| Conflating Enterprise “Ratios” with Phase 6 PSX ratios | Different engines and inputs |

**Guidance for integration:** keep Enterprise fraud UI labels as-is (no rename per instructions), but when CCAI ships, use **distinct navigation and disclaimers** so users cannot confuse ledger/planted fraud demos with Cross-Company Financial Anomaly Intelligence.

---

## 6. What should stay unchanged

- Tab names and fraud-module code paths.  
- `/api/analyze` planted/ledger behaviour.  
- Prisma ledger/history models.  
- Claims ↔ SYS snapshot relationship.

CCAI should be additive, not a rewrite of this module.
