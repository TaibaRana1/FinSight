# Finding ↔ Evidence ↔ Observation Map

**Status:** COMPLETE  
**Purpose:** Document how a CCAI finding connects to observations, evidence, company, reporting period, and source PDF.

---

## 1. Relationship diagram

```mermaid
flowchart TB
  subgraph company [Company context]
    C["company_id = ticker\ne.g. KOHC"]
    Y["financial_year\ne.g. 2022"]
    B["reporting_basis\nseparate | consolidated | unconsolidated"]
  end

  subgraph observations [Observations]
    O["corrected_observations.csv\nobservation_id"]
  end

  subgraph findings [Findings - separate corpora]
    F13["Phase 13 unified_findings\nsource_finding_id"]
    F14["Phase 14 peer_anomaly_results\nanomaly_id"]
    F17["Phase 17 new_findings\nfinding id / detector"]
  end

  subgraph explanations [Explanations]
    E["explanation_id EXP_*"]
  end

  subgraph evidence [Evidence rows]
    EV13["phase13/finding_evidence.csv"]
    EV17["experimental_finding_evidence.csv"]
    EV18["phase18 observation_mapping /\nremediated_findings"]
  end

  subgraph pdf [Source document]
    P["pdf_relative_path\n+ pdf_page / source_pdf_page_number"]
  end

  C --> F13
  Y --> F13
  B --> F13
  O -->|ratio / rule inputs| F13
  O -->|Phase 17 analytics| F17
  F13 --> E
  E --> EV13
  EV13 --> O
  EV13 --> P
  O --> P
  F14 -.->|peer corpus only| C
  F17 --> EV17
  EV17 --> EV18
  EV18 --> O
```

---

## 2. Identifier formats (verified examples)

| Concept | Format | Example |
| --- | --- | --- |
| Company | uppercase PSX ticker | `KOHC`, `LUCK`, `ILP` |
| Period | `financial_year` int; observations also `reporting_period=FY2022` | `2022` |
| Basis (observations) | `separate`, `consolidated`, `unconsolidated` | `separate` |
| Basis (Phase 14 peer groups) | Harmonized `standalone` (= separate \| unconsolidated); consolidated isolated | `standalone` |
| Peer finding | `ANOM_{seq}_{TICKER}_{year}_{basis}_{metric}` | `ANOM_00003_KOHC_2022_separate_asset_turnover` |
| Cross finding | `CS_{seq}_{TICKER}_{year}_{basis}_{R#}` | `CS_00041_ATRL_2023_consolidated_R5` |
| Historical finding | `HIST_{seq}_{TICKER}_{year}_{basis}_{metric}` | `HIST_00008_MLCF_2025_consolidated_current_assets` |
| Explanation | `EXP_{seq}_P7_{source_finding_id}` (peer/hist) or P8 for cross | `EXP_00001_P7_ANOM_00003_KOHC_2022_separate_asset_turnover` |
| Observation | `{TICKER}_FY{year}_{BASIS}_{STMT}_{metric}_{CUR\|CMP}_{year}` | `KOHC_FY2022_SEPARATE_PL_revenue_CUR_2022` |
| Peer group | `{industry}\|FY{year}\|{basis_key}\|{ratio}\|PKR` | `cement\|FY2022\|separate\|asset_turnover\|PKR` |

---

## 3. Join paths by corpus

### 3.1 Phase 13 (canonical multi-detector)

```
unified_findings.source_finding_id
  ↔ finding_evidence.source_finding_id / explanation_id
  ↔ finding_evidence.source_observation_id
  ↔ (post-remediation) corrected_observations.observation_id
       [note: Phase 13 was computed on expanded observations;
        Stage B IDs mostly align; use Phase 18-style care for rebinds]
  ↔ finding_evidence.pdf_relative_path + pdf_page
```

Key columns on `unified_findings.csv`:

`explanation_id, source_finding_id, source_phase, company_id, company_name, sector, peer_sector, financial_year, reporting_basis, finding_type, rule_or_metric_id, metric_name, detection_method, original_status, original_severity, method_agreement_count, explanation_status, evidence_completeness, …`

Key columns on `finding_evidence.csv`:

`explanation_id, source_finding_id, metric_name, financial_value, financial_year, reporting_basis, source_observation_id, report_filename, pdf_relative_path, pdf_page, period_designation, …`

### 3.2 Phase 14 (expanded peer)

```
peer_anomaly_results.anomaly_id  (filter is_anomaly=yes)
  ↔ company_id, financial_year, reporting_basis / peer_basis_key
  ↔ source_observation_ids (semicolon-separated; may be empty on some standalone rows)
  ↔ source_pdf_relative_paths
```

**Known limitation (documented, not silently fixed):** Phase 14 CSVs were not rewritten by Phase 18; some standalone rows may lack finding-level OIDs. Phase 18 fixed provenance code and Phase 17 overlay only.

### 3.3 Phase 17 + 18 (experimental)

```
new_findings.csv
  ↔ experimental_finding_evidence.csv
  ↔ phase18/observation_mapping.csv + remediated_findings.csv  (for 15 previously incomplete peer rows)
  ↔ corrected_observations / experimental_observations
  ↔ pdf paths + pages
```

After Phase 18 overlay: **52/52** experimental findings have complete evidence lineage (per `phase18_completion_report.md` / Phase 19 evaluation).

### 3.4 Phase 19 (evaluation relationships)

```
finding_relationships.csv: finding_id_a ↔ finding_id_b
  across Phase 13 + 14 + 17 corpora
```

Distinct from Phase 13 `finding_relationships.csv` (explanation_id pairs within unified set).

---

## 4. Worked example (Phase 13 peer)

| Step | Value |
| --- | --- |
| Finding | `ANOM_00003_KOHC_2022_separate_asset_turnover` |
| Explanation | `EXP_00001_P7_ANOM_00003_KOHC_2022_separate_asset_turnover` |
| Company / year / basis | `KOHC` / `2022` / `separate` |
| Observations (evidence) | e.g. `KOHC_FY2022_SEPARATE_PL_revenue_CUR_2022`, total assets OID |
| PDF | `data/raw/psx/cement/KOHC/annual/FY2022.pdf` |
| Pages | e.g. 54 / 53 on evidence rows |

---

## 5. Observation store columns relevant to CCAI

From `corrected_observations.csv` (first fields verified):

`observation_id, company_id, ticker, company_name, sector, peer_sector, financial_year, reporting_period, … metric_name, … analysis_value_pkr, … reporting_basis, … source_pdf_relative_path, source_pdf_page_number, … quarantine_flag, …`

**Rules for future CCAI reads:**

1. Missing observation ≠ zero value.
2. Quarantined rows must remain quarantined.
3. Prefer Stage B `corrected_observations.csv` for display of financial values after remediation.
4. Do not rewrite observation files from CCAI.

---

## 6. Evidence completeness semantics

| Signal | Meaning |
| --- | --- |
| `evidence_completeness=complete` on unified finding | Explanation has required evidence rows |
| Phase 19 `evidence_quality_audit.csv` | Cross-corpus audit (365/365 complete rows reported in evaluation_limitations) |
| Observation-record page check | File exists + page number present ≠ visual PDF audit |
| Phase 18 `pdf_page_verification.csv` | Targeted verification artefacts |

---

## 7. What CCAI must not do with these links

- Substitute a different company's observation when an OID is missing.
- Invent page numbers.
- Treat Phase 19 severity as fraud probability.
- Collapse Phase 13/14/17 into one untagged list without corpus labels.
- Promote Phase 17 experimental findings into the Phase 13 unified catalogue.
