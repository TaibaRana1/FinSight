# CCAI API Requirements

Goal: expose Cross-Company Financial Anomaly Intelligence (Phase 13–19) through a dedicated application interface **without** mixing Enterprise fraud/ledger scores or Mid-2 SYS claim trust.

---

## 1. Capabilities to expose

| Capability | User need |
| --- | --- |
| Peer-relative findings | Browse/filter by company, year, industry, metric, method agreement |
| Cross-statement inconsistencies | Show rule ID R1–R6, status, severity band, condition |
| Historical anomalies | Show metric YoY %, pool size, methods |
| Company-year investigation | Aggregate all detectors + relationships for one issuer-year |
| Related findings | Phase 19 relationship pairs (preserve both findings) |
| Supporting observations | Observation IDs, values, statement type |
| PDF page references | Relative path + page; open/download if files available locally |
| Evidence-grounded explanations | Template text from findings / Phase 13 explanations |
| Eligibility & limitations | Detector participate flags; Phase 19 limitation notes; R5 proxy warning |

---

## 2. What can be consumed directly (file-backed)

| Artefact | Direct use |
| --- | --- |
| `phase13/unified_findings.csv` | Canonical finding index (313) |
| `phase13/finding_evidence.csv` | Evidence rows (717) |
| `phase13/peer_anomaly_results.csv` | Peer detail stats |
| `phase13/cross_statement_results.csv` | Cross detail (filter flagged statuses) |
| `phase13/historical_anomaly_results.csv` | Hist detail (`is_anomaly=yes`) |
| `phase14/peer_anomaly_results.csv` | Expanded peer corpus (label as Phase 14) |
| `phase17/.../new_findings.csv` | Experimental overlay (label Phase 17) |
| `phase18/.../remediated_findings.csv` | Evidence overlay for 15 peers |
| `phase18/.../affected_findings.csv` | Lineage recovery audit |
| `phase19/.../finding_relationships.csv` | Related pairs |
| `phase19/.../peer|cross|historical_*_quality.csv` | Research-quality badges |
| `phase12b_reconciliation/canonical_capability_readiness.csv` | Eligibility |
| `phase15/.../corrected_observations.csv` | Observation lookup by ID |
| `docs/research_report/company_inventory_authoritative.csv` | Company layers (until registry facade exists) |

**Merge rule for Phase 17 peer evidence:** prefer Phase 18 remediated OID/PDF fields when `finding_id` matches; never rewrite Phase 17 file on disk.

---

## 3. What requires transformation / adapters

| Need | Why adapter |
| --- | --- |
| Unified finding DTO | Columns differ across peer/cross/hist/unified/experimental |
| Company-year summary | Aggregate + join relationships + eligibility |
| PDF URL resolution | Map `source_pdf_relative_path` → static file server or signed local path; handle gitignored raw PDFs missing in deploy |
| Corpus tagging | UI must show `canonical_phase13` vs `canonical_phase14_peer` vs `experimental_phase17` |
| Severity display | Map heuristic labels; show disclaimer “not fraud probability” |
| Pagination/search | CSVs are fine for FYP size; still need query layer |
| AuthZ | New routes should not reuse ledger company tokens as PSX issuer identity |

### Suggested DTO (logical)

```text
CcaiFinding {
  finding_id, corpus, detector,
  company_id, company_name, industry,
  financial_year, reporting_basis,
  metric_or_rule, observed_value, benchmark,
  methods, method_agreement_count,
  severity_label, statistical_meaningfulness?,
  explanation,
  evidence: [{ observation_id, metric, value, pdf_path, page }],
  related_finding_ids: [],
  limitations: [],
  fraud_claim: "none_not_applicable"
}
```

---

## 4. Proposed API surface (new—do not overload `/api/analyze`)

| Method | Path | Behaviour |
| --- | --- | --- |
| GET | `/api/ccai/health` | Artefact paths present + checksums optional |
| GET | `/api/ccai/companies` | Registry facade / inventory + eligibility |
| GET | `/api/ccai/findings` | Filter: detector, company, year, corpus |
| GET | `/api/ccai/findings/:id` | Detail + evidence + explanation |
| GET | `/api/ccai/companies/:id/years/:year` | Investigation summary |
| GET | `/api/ccai/relationships` | Phase 19 pairs (optional filters) |
| GET | `/api/ccai/observations/:id` | Observation record |
| GET | `/api/ccai/pdf` | Stream local PDF by relative path (allowlist `data/raw/`) |
| GET | `/api/ccai/meta/eligibility` | Readiness table |
| GET | `/api/ccai/meta/limitations` | Static + Phase 19 excerpts |

**Explicit non-goals for v1:** re-running detectors on request; writing to Phase CSVs; computing Enterprise `riskScore` from peer Z-scores.

---

## 5. Frontend surface (recommended)

New Enterprise section **or** separate route group, e.g. `/ccai`:

1. Company directory (layer badges: shell / catalogue-only / eligible).  
2. Findings browser.  
3. Company-year investigation.  
4. Evidence drawer (obs + PDF page).  
5. Research limitations banner on every view.

**Do not** place CCAI findings inside Structured/DBSCAN or Smart Audit risk trend charts.

---

## 6. Deployment constraints

- `data/raw/` PDFs may be absent on GitHub clones (gitignored). API must degrade: show path + page even if file missing.  
- Phase artefacts are CSV—acceptable for FYP; optional later import to read-only DB tables **copied from** artefacts, not replacing them.
