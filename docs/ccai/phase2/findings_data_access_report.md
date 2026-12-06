# Findings Data Access Report

**Status:** COMPLETE

---

## 1. Corpora (never summed as unique anomalies)

| Corpus key | Source file | Count | Experimental |
| --- | --- | ---: | --- |
| `phase13_unified` | `data/processed/phase13/unified_findings.csv` | **313** | no |
| `phase14_peer` | `data/processed/phase14/peer_anomaly_results.csv` (`is_anomaly=yes`) | **177** | no |
| `phase17_experimental` | `data/processed/phase17_experimental_evaluation/new_findings.csv` | **52** | **yes** |

Phase 18 lineage overlays enrich Phase 17 observation IDs without rewriting Phase 17 CSV.  
Phase 19 evaluation artefacts are available via coverage/limitations context, not as new findings.

---

## 2. FindingRecord fields

`finding_id`, `corpus`, `finding_type`, `company_id`/`ticker`, `financial_year`, `reporting_basis`, `source_phase`, `detector`, `metric_name`, `severity`, `explanation`, `explanation_id`, `evidence_completeness`, `evidence_available`, `observation_ids`, `experimental`, `provenance`.

Provenance always retains source file path and research-limitation notes (“investigative signal / not fraud”).

---

## 3. Access API (Python)

```python
from ccai.findings_service import FindingsService, CORPUS_PHASE13
svc = FindingsService()
svc.counts_by_corpus()
svc.list_corpus(CORPUS_PHASE13)
svc.get("ANOM_00003_KOHC_2022_separate_asset_turnover", corpus=CORPUS_PHASE13)
```

Or via boundary: `CcaiDataAccess().list_findings(corpus=...)`.

---

## 4. Integrity rules applied

- Original finding IDs preserved
- No regeneration / recalculation
- Experimental flag forced true for Phase 17
- Phase 14 OID gaps reported in provenance (`oid_limitation`) rather than silently filled from unrelated companies
