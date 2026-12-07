# FinSight Milestone 5 — Research Evaluation Report

**Evaluation version:** `m5-v1`  
**Generated (UTC):** `2026-12-07T18:05:56+00:00`  
**Machine-readable results:** `data/evaluation/milestone5/evaluation_results.json`

## 1. Research question

Does combining financial data reliability, historical financial behaviour, and peer-relative analysis produce more **traceable and informative** financial intelligence than examining these perspectives independently?

This evaluation does **not** assume the answer is yes. It tests whether the consolidated dossier adds *traceable structure and honest coverage communication* without unsupported conclusions.

## 2. Dataset descriptions and coverage

| Lane | Coverage | Provenance |
|---|---|---|
| Trust | SYS FY2024–FY2025 Mid-2 gold | `FinSight Final iteration/data/` |
| Temporal | Causes Tier A (8 companies), frozen Phase 2 | `data/cause_identification/` |
| Cross-company | Phase 14 peer anomalies + Phase 19 audits | `data/processed/phase14`, `phase19_research_evaluation` |
| Dossier | Platform registry SYS + Tier A | `data/platform/company_registry.json` |

Fraud & Transaction Intelligence is excluded from this financial-statement evaluation.

## 3. Evaluation methodology

- **Reuse first:** Mid-2 verification artefacts; Causes freezes; Phase 19 quality/robustness CSVs.
- **No label fabrication:** P/R/F1 omitted where expert labels do not exist.
- **Tolerances:** Mid-2 metric comparisons use relative tolerance `1e-06` and absolute `1e-09` (not rounded string equality).
- **Dossier:** factual checklist rubric separate from subjective readability.
- **Harness:** `scripts/evaluation/` — deterministic, read-only wrt frozen corpora.

## 4. Metrics and definitions

| Metric | Definition | Used when |
|---|---|---|
| Claim support rate | supported / total independent claims | Trust |
| Within-tolerance rate | metric pairs matching reference under tol | Trust |
| Mean relative error | mean(|obs-ref|/|ref|) | Trust |
| Classification counts | ANOMALOUS/WATCH/NORMAL/… | Causes |
| Evidence coverage rate | findings with evidence refs / findings | Causes adapter |
| Peer evidence OID coverage | anomalies with source_observation_ids | CCAI Phase 14 |
| Peer group size histogram | distribution of peer_group_size | CCAI |
| Phase 19 robustness deltas | threshold sensitivity flag counts | CCAI (reused) |
| Dossier weighted checklist | factual pass/fail rubric | Dossier |
| Relationship counts | synthesis relationships by type | Experiments |

Precision/recall/F1: **not reported** (no expert fraud/anomaly labels).

## 5. Results by module

### 5.1 Trust (SYS)

- Independent verification: **17/17** supported; contradicted=0; unverifiable=0; support_rate=**1.0**.
- Metric vs reference pairs: **6/9** within tolerance; mean relative error=**0.0018105336541861328**.
- Claim support is a verification outcome against filing-derived references — **not** a fraud score.

### 5.2 Temporal (Causes)

- Tier A Phase 2 classification distribution: `{'INSUFFICIENT_HISTORY': 225, 'NORMAL': 145, 'WATCH': 47, 'ANOMALOUS': 25}`.
- Priority-period flagged rows (ANOMALOUS/WATCH in FY2024–FY2025): 72.
- Adapter evidence coverage totals: `{'temporal_anomaly_findings': 72, 'with_evidence_references': 72, 'evidence_coverage_rate': 1.0}`.
- P/R/F1 withheld (circular if scored against detector's own thresholds).

### 5.3 Cross-company (CCAI)

- Phase 14 anomalies (`is_anomaly=yes`): **177** (Tier A subset **121**).
- Source observation IDs present: **56**; absent: **121**.
- Peer groups with size < 3 among anomalies: **10**.
- Phase 19 robustness experiments reused: **15** (threshold sensitivity only).

### 5.4 Dossier

- Aggregate factual rubric: passed **90/90**, weighted_score=**1.0**.
- Subjective readability: **not scored** (human protocol designed, not executed).

## 6. Cross-module case studies

### Experiment 1 — Causes + CCAI (Tier A, FY2024/FY2025)

- Companies with both perspectives in priority periods: **7**/8.
- Companies with related-family overlap relationships: **5**/8.
- Companies with exact metric-name overlap: **0**/8.
- Interpretation: Exact metric-name overlap between Causes line-items and CCAI ratio panels is expected to be zero. Related-family overlaps, when present, are complementary perspectives with disclosed non-equivalence — not confirmation of fraud or causation. Single-perspective findings remain informative alone.

### Experiment 2 — Trust-only SYS

- Three-module experiment?: **False**
- Module states: `{'mid2_trust': 'completed_with_findings', 'cause_identification': 'not_integrated', 'ccai': 'not_integrated', 'enterprise_fraud': 'not_integrated'}`
- Dossier communicates unavailable Temporal/CCAI: `{'causes_state': 'not_integrated', 'ccai_state': 'not_integrated', 'executive_mentions_not_contributing': True, 'cross_company_findings_empty': True}`
- Interpretation: SYS evaluates Trust verification and metric consistency only. The dossier correctly withholds Temporal and CCAI analyses rather than fabricating empty completed results.

### Experiment 3 — Dossier vs independent reports

- Cases with added traceable relationships: **3**
- Interpretation: The consolidated dossier adds structured cross-module relationships and an executive summary grounded in finding counts. It does not merge scores or assert improved analyst decisions without human evaluation.
- Human decision-making improvement: **not claimed**.

## 7. Error analysis

See `data/evaluation/milestone5/error_analysis.md` for representative cases (metric mismatches if any, missing OIDs, small peer groups, explanation over-claim risks, rubric failures).

## 8. Dossier evaluation results

Per-company rubric outcomes are in `evaluation_results.json` → `modules.dossier.per_company`.  
Synthesis adds structured relationships and executive summaries without merging incompatible scores.

## 9. Limitations

- No expert-labelled fraud/anomaly ground truth in repository.
- Trust evaluation is SYS-only.
- Causes and CCAI use different metric granularities (line items vs ratios).
- Phase 19 evidence completeness ≠ visual PDF verification of every page.
- Human usefulness study not executed.

## 10. Threats to validity

- **Construct:** statistical anomalies may not match analyst notions of “true” anomalies.
- **Internal:** related-family links could be over-interpreted as confirmation if disclosures are ignored.
- **External:** Tier A / SYS coverage does not generalise to all PSX issuers.
- **Conclusion validity:** checklist pass rates measure dossier honesty/traceability, not investment performance.

## 11. Conclusions supported by results

1. **Independently**, Trust, Causes, and CCAI each produce inspectable, provenance-linked outputs with disclosed limits.
2. **Combining** perspectives in the dossier yields additional *traceable relationships* and clearer module-availability communication (especially SYS non-coverage and Tier A complementary signals).
3. The combination does **not**, on current evidence, justify claims of fraud detection accuracy, causal proof, or proven better human decisions — those require labels and/or human studies that are not present.
4. Therefore, relative to the research question: the consolidated dossier is **more traceable and structurally informative** than isolated reports for supported companies, while remaining **epistemically conservative** about decision quality and accuracy.

## Appendix — How to reproduce

```bash
python scripts/evaluation/run_evaluation.py
```

Regression suites (separate from research metrics) should still be run for freezes/tests as documented in Milestone 1–4.
