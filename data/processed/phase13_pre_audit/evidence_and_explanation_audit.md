# Evidence and Explanation Audit

---

## 1. Research pipeline (Phase 9) — primary CCAI path

### Execution path

```text
Phase 7 is_anomaly=yes + Phase 8 potential/detected
  → unify.py
  → evidence.py retrieve Phase 6 observations by observation_id / metric keys
  → explain_templates.py deterministic text
  → finding_evidence.csv + unified_findings.csv + company summaries
```

Modules: `scripts/evidence_explanations/*`, `scripts/run_phase9_explanations.py`.

### Provenance fields linked (verified in code + sample counts)

For each evidence row, `observation_to_evidence` maps:

- Company / metric / financial value (exact + display round)
- Year, reporting basis, currency, unit
- `source_observation_id`
- `report_filename`, `pdf_relative_path`, `pdf_page`
- extraction / validation / availability statuses

Stored Phase 9:

| Artefact | Count |
| --- | ---: |
| unified_findings | 203 |
| finding_evidence | 471 |
| blank `pdf_page` | **0** |

`validation_checks.csv` (stored): provenance match pass; observation IDs exist in Phase 6; no basis mix; no synthetic in unified; no fraud score populated.

### Are explanations from actual detections?

**Yes** for research Phase 9: templates interpolate real finding fields and retrieved observation values. Not generic lorem text. Synthetic explanations exist only in separate synthetic outputs.

### Gaps / weaknesses

| Issue | Severity | Evidence |
| --- | --- | --- |
| No visual PDF page verification | High for claim strength | Phase 10 `visual_pdf_page_verified=no_automated_only`; ISSUE-018 in prior research issues CSV |
| Not connected to any UI | High for demo | Enterprise/Flask do not read `finding_evidence.csv` |
| Limited to Phase 6-backed P7/P8 findings | High for Phase 13 | Expanded observations unused |
| Display rounding helper | Low | Exact value retained separately — OK if UI uses exact field |
| `extraction_confidence` copied | Medium | Not a calibrated explanation confidence; easy to misread |
| Related-finding pairing only programmatic | Medium | 6 related pairs noted; not independent confirmation |

### Fraud / confidence language

Templates repeatedly state “not a fraud classification.” Phase 10 Experiment C audits for forbidden fraud/confidence language. Stored validation: `no_fraud_score_populated` pass.

---

## 2. Mid-2 / Enterprise SYS evidence (separate stack)

- Mid-2 cleaned JSON includes `pdf_page` for SYS facts (`mid2_web.py`).
- Enterprise `sys.ts` snapshot embeds selected SYS pages.
- This is **single-company claim verification**, not multi-company anomaly explanation.
- Must not be presented as Phase 9 CCAI evidence coverage.

---

## 3. Root POC verification

- `verification_engine.py` / `claim_extractor.py` operate on fictional `data/sample_data.py`.
- Evaluative/comparative claims return unverifiable (no peer dataset) — honest for POC, irrelevant to PSX research.

---

## 4. Verdict on “genuinely evidence-grounded”

| Question | Answer |
| --- | --- |
| Are Phase 9 explanations tied to numeric findings? | **Yes** |
| Are PDF path/page present on evidence rows? | **Yes** (automated copy from extraction) |
| Are pages human-verified against PDFs? | **No** |
| Can every anomaly cite company, indicator, value, year, basis, observation ID? | **Yes** for stored P9 rows with complete retrieval |
| Fabricated financial figures in P9 real outputs? | **No evidence found** |
| Ready as Phase 13 explanation backbone? | **Yes, after rewiring inputs to expanded+new findings** |

**Classification:** Partially implemented / implemented but not properly validated (visual page audit missing; UI missing; expanded dataset missing).
