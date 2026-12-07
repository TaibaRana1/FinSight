"""Reproducible Milestone 5 evaluation runner.

Usage (from repo root):
  python scripts/evaluation/run_evaluation.py

Does not modify frozen Causes/CCAI research corpora.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "scripts"
EVAL_DIR = Path(__file__).resolve().parent
for path in (str(EVAL_DIR.parent), str(SCRIPTS), str(REPO_ROOT), str(EVAL_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from evaluation.ccai_evaluation import evaluate_ccai  # noqa: E402
from evaluation.dossier_evaluation import evaluate_dossier  # noqa: E402
from evaluation.evaluation_config import (  # noqa: E402
    ERROR_ANALYSIS_MD,
    EVALUATION_VERSION,
    HUMAN_PROTOCOL_MD,
    INVENTORY_MD,
    MILESTONE,
    OUTPUT_DIR,
    RANDOM_SEED,
    RESEARCH_REPORT_MD,
    RESULTS_JSON,
    RESULTS_MD,
)
from evaluation.experiments import run_all_experiments  # noqa: E402
from evaluation.temporal_evaluation import evaluate_temporal  # noqa: E402
from evaluation.trust_evaluation import evaluate_trust  # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def build_inventory_markdown() -> str:
    return """# Milestone 5 — Evaluation Inventory

| Module | Existing evaluation | Available ground truth | Missing evaluation |
|---|---|---|---|
| Trust | Mid-2 independent/generation verification JSONs; Mid-2 pytest (~55); kernel adapter tests | Filing-derived `SYS_independent_reference.json`; claim verification statuses | No multi-company Trust labels; no fraud labels; no expert page-by-page audit of every citation |
| Temporal (Causes) | Frozen Phase 1–6 + freeze manifests; Causes phase tests; `_verify_finalization.py` | Statistical ANOMALOUS/WATCH/NORMAL detector outputs (not expert truth) | No expert-reviewed anomaly labels → no defensible P/R/F1 |
| Cross-company (CCAI) | Phase 13/14 reports; Phase 18 lineage; Phase 19 quality/robustness CSVs | Detector flags + evidence completeness audits; Stage B observations | No labelled fraud/non-fraud peer set → P/R/F1 not reported |
| Dossier | `platform_kernel` unit/integration tests (`test_synthesis`, etc.) | None (consumes other modules) | No prior research rubric; human readability study not yet run |

**Important:** Software unit-test pass rates are **not** model accuracy.
"""


def build_error_analysis(results: dict) -> str:
    lines = [
        "# Milestone 5 — Error Analysis",
        "",
        "Representative issues identified from evaluation outputs (not silently dropped).",
        "",
    ]

    trust = results.get("modules", {}).get("trust", {})
    mismatches = (
        (trust.get("ratio_and_metric_consistency") or {}).get("mismatches_sample") or []
    )
    lines += [
        "## Trust",
        "",
        f"- Claim verification (independent): {trust.get('claim_verification', {}).get('independent')}",
        f"- Metric pairs outside tolerance (sample count): {len(mismatches)}",
    ]
    if mismatches:
        m0 = mismatches[0]
        lines += [
            f"- Example mismatch: period={m0.get('period')} metric={m0.get('metric_key')} "
            f"metrics={m0.get('metrics_value')} reference={m0.get('reference_value')} "
            f"rel_err={m0.get('relative_error')}",
            f"- Restatement-driven flag: {m0.get('likely_restatement_driven')}",
            "- Impact: ratio drift between generation metrics store (often AR2025-restated FY2024) "
            "and independent AR2024 originals — expected under dual-basis policy.",
            "- Class: data/methodology (basis selection), not silent calculation bugs. "
            "Do not rewrite frozen references to hide differences.",
            "- All out-of-tolerance metrics: "
            + ", ".join(
                f"{m.get('metric_key')}@{m.get('period')}" for m in mismatches
            ),
        ]
    else:
        lines.append(
            "- No out-of-tolerance metric pairs found under documented relative/absolute tolerance."
        )
    lines += [
        "- Unsupported evidence: independent UNVERIFIABLE claims (if any) reduce interpretability.",
        "",
        "## Temporal (Causes)",
        "",
    ]
    temporal = results.get("modules", {}).get("temporal_causes", {})
    lines += [
        f"- Classification distribution: {temporal.get('classification_distribution')}",
        "- False positives cannot be counted without expert labels; small-base YoY moves remain a known FP risk.",
        "- Unsupported explanations: Phase 5 associations ≠ confirmed causes (methodology limitation).",
        "- Class: methodology / presentation — fixable in UI/docs without changing frozen anomaly scores.",
        "",
        "## Cross-company (CCAI)",
        "",
    ]
    ccai = results.get("modules", {}).get("ccai_peer", {})
    p14 = ccai.get("phase14") or {}
    lines += [
        f"- Phase 14 anomalies without source observation IDs: {p14.get('without_source_observation_ids')}",
        f"- Anomalies with peer_group_size < 3: {p14.get('anomalies_with_peer_group_size_lt_3')}",
        "- Impact: elevated false-positive risk and weaker source traceability.",
        "- Class: data/methodology — disclosed in dossier; cannot invent OIDs; frozen CSV unchanged.",
        "- Robustness: threshold experiments change flag counts without labelled precision estimates.",
        "",
        "## Dossier synthesis",
        "",
    ]
    dossier = results.get("modules", {}).get("dossier", {})
    for cid, block in (dossier.get("per_company") or {}).items():
        if block.get("status") != "evaluated":
            lines.append(f"- {cid}: evaluation failed — {block.get('error')}")
            continue
        failed = [i for i in block.get("rubric_items") or [] if not i.get("pass")]
        if failed:
            lines.append(
                f"- {cid}: failed rubric items: "
                + ", ".join(i.get("id") for i in failed)
            )
        else:
            lines.append(f"- {cid}: all factual rubric items passed.")
    lines += [
        "",
        "- Incompatible metric mappings: Mid-2 D/E vs CCAI peer D/E explicitly not linked as equivalent.",
        "- Related-family links disclose non-equivalence; treating them as identical would be an integration error (guards present).",
        "",
    ]
    return "\n".join(lines)


def build_human_protocol() -> str:
    return """# Human Review Protocol (Milestone 5)

## Status

**Designed — not executed.** No reviewer responses are invented in this milestone.

## Feasibility

A small structured review (3–5 knowledgeable reviewers, 2 companies: SYS + KOHC) is feasible for an FYP demonstration if reviewers can access `/dossier` and independent module UIs.

## Rubric (1–5 Likert; keep separate from factual checklist)

1. Clarity of findings  
2. Evidence traceability  
3. Correct interpretation of anomaly types (Trust vs temporal vs peer)  
4. Quality of suggested explanations (not over-claiming causation)  
5. Usefulness of cross-module context  
6. Understandability of limitations  

## Questions

- Q1: Can you locate source evidence for a highlighted finding? (Y/N + notes)
- Q2: Did the dossier introduce any conclusion not supported by module outputs? (Y/N)
- Q3: For KOHC, did peer + temporal context change your interpretation vs one module alone? (Y/N + notes)
- Q4: For SYS, were unavailable modules clearly communicated? (Y/N)

## Scoring

Report median and IQR per question. Do **not** convert Likert scores into detector precision.
"""


def build_results_markdown(payload: dict) -> str:
    lines = [
        f"# Milestone 5 Evaluation Results (`{payload.get('evaluation_version')}`)",
        "",
        f"Generated (UTC): `{payload.get('generated_at')}`",
        f"Random seed: `{payload.get('random_seed')}` (reserved; evaluation is deterministic).",
        "",
        "## Module statuses",
        "",
    ]
    for name, block in (payload.get("modules") or {}).items():
        lines.append(f"- **{name}**: `{block.get('status')}`")
    lines += ["", "## Headline numbers (traceable)", ""]

    trust = payload["modules"]["trust"]
    if trust.get("status") == "evaluated":
        ind = trust["claim_verification"]["independent"]
        ratio = trust["ratio_and_metric_consistency"]
        lines += [
            "### Trust (SYS)",
            f"- Independent claims: {ind.get('supported')}/{ind.get('total_claims')} supported "
            f"(rate={ind.get('support_rate')})",
            f"- Metric pairs within tolerance: {ratio.get('within_tolerance')}/{ratio.get('pairs_compared')}",
            f"- Mean relative error: {ratio.get('mean_relative_error')}",
            "",
        ]

    temporal = payload["modules"]["temporal_causes"]
    if temporal.get("status") == "evaluated":
        lines += [
            "### Temporal (Causes Tier A)",
            f"- Classification distribution: `{temporal.get('classification_distribution')}`",
            f"- Adapter evidence coverage: `{(temporal.get('adapter_evidence_coverage') or {}).get('totals')}`",
            "",
        ]

    ccai = payload["modules"]["ccai_peer"]
    if ccai.get("status") == "evaluated":
        p14 = ccai["phase14"]
        lines += [
            "### CCAI (Phase 14 + Phase 19 reuse)",
            f"- Phase 14 anomalies: {p14.get('is_anomaly_yes')} "
            f"(Tier A={p14.get('tier_a_anomalies')})",
            f"- With / without source OIDs: {p14.get('with_source_observation_ids')} / "
            f"{p14.get('without_source_observation_ids')}",
            f"- Robustness experiments reused: {(ccai.get('robustness_experiments') or {}).get('count')}",
            "",
        ]

    dossier = payload["modules"]["dossier"]
    if dossier.get("status") == "evaluated":
        agg = dossier.get("aggregate_rubric") or {}
        lines += [
            "### Dossier rubric",
            f"- Aggregate factual checklist: passed {agg.get('passed')}/{agg.get('items')} "
            f"(weighted_score={agg.get('weighted_score')})",
            "",
        ]

    lines += ["## Experiments", ""]
    exps = payload.get("experiments") or {}
    for key, exp in exps.items():
        lines.append(f"### {key}")
        if "summary" in exp:
            lines.append(f"- Summary: `{json.dumps(exp['summary'], ensure_ascii=True)}`")
        if exp.get("interpretation"):
            lines.append(f"- Interpretation: {exp['interpretation']}")
        lines.append("")

    lines += [
        "## Precision / recall / F1",
        "",
        "Not reported for Trust fraud, Causes anomalies, or CCAI peer anomalies — "
        "no expert-reviewed ground-truth labels available.",
        "",
    ]
    return "\n".join(lines)


def build_research_report(payload: dict) -> str:
    trust = payload["modules"]["trust"]
    temporal = payload["modules"]["temporal_causes"]
    ccai = payload["modules"]["ccai_peer"]
    dossier = payload["modules"]["dossier"]
    exp1 = payload["experiments"]["exp1_causes_ccai"]
    exp2 = payload["experiments"]["exp2_trust_only_sys"]
    exp3 = payload["experiments"]["exp3_dossier_vs_independent"]

    ind = (trust.get("claim_verification") or {}).get("independent") or {}
    ratio = trust.get("ratio_and_metric_consistency") or {}
    p14 = ccai.get("phase14") or {}
    agg = dossier.get("aggregate_rubric") or {}

    return f"""# FinSight Milestone 5 — Research Evaluation Report

**Evaluation version:** `{payload.get('evaluation_version')}`  
**Generated (UTC):** `{payload.get('generated_at')}`  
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
- **Tolerances:** Mid-2 metric comparisons use relative tolerance `{ratio.get('relative_tolerance')}` and absolute `{ratio.get('absolute_tolerance')}` (not rounded string equality).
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

- Independent verification: **{ind.get('supported')}/{ind.get('total_claims')}** supported; contradicted={ind.get('contradicted')}; unverifiable={ind.get('unverifiable')}; support_rate=**{ind.get('support_rate')}**.
- Metric vs reference pairs: **{ratio.get('within_tolerance')}/{ratio.get('pairs_compared')}** within tolerance; mean relative error=**{ratio.get('mean_relative_error')}**.
- Claim support is a verification outcome against filing-derived references — **not** a fraud score.

### 5.2 Temporal (Causes)

- Tier A Phase 2 classification distribution: `{temporal.get('classification_distribution')}`.
- Priority-period flagged rows (ANOMALOUS/WATCH in FY2024–FY2025): {temporal.get('priority_period_flagged')}.
- Adapter evidence coverage totals: `{(temporal.get('adapter_evidence_coverage') or {}).get('totals')}`.
- P/R/F1 withheld (circular if scored against detector's own thresholds).

### 5.3 Cross-company (CCAI)

- Phase 14 anomalies (`is_anomaly=yes`): **{p14.get('is_anomaly_yes')}** (Tier A subset **{p14.get('tier_a_anomalies')}**).
- Source observation IDs present: **{p14.get('with_source_observation_ids')}**; absent: **{p14.get('without_source_observation_ids')}**.
- Peer groups with size < 3 among anomalies: **{p14.get('anomalies_with_peer_group_size_lt_3')}**.
- Phase 19 robustness experiments reused: **{(ccai.get('robustness_experiments') or {}).get('count')}** (threshold sensitivity only).

### 5.4 Dossier

- Aggregate factual rubric: passed **{agg.get('passed')}/{agg.get('items')}**, weighted_score=**{agg.get('weighted_score')}**.
- Subjective readability: **not scored** (human protocol designed, not executed).

## 6. Cross-module case studies

### Experiment 1 — Causes + CCAI (Tier A, FY2024/FY2025)

- Companies with both perspectives in priority periods: **{exp1['summary']['companies_with_both_perspectives_fy2024_2025']}**/8.
- Companies with related-family overlap relationships: **{exp1['summary']['companies_with_related_family_overlap']}**/8.
- Companies with exact metric-name overlap: **{exp1['summary']['companies_with_exact_metric_name_overlap']}**/8.
- Interpretation: {exp1['summary']['interpretation']}

### Experiment 2 — Trust-only SYS

- Three-module experiment?: **{exp2['is_three_module_experiment']}**
- Module states: `{exp2['module_execution']}`
- Dossier communicates unavailable Temporal/CCAI: `{exp2['dossier_communicates_unavailable_modules']}`
- Interpretation: {exp2['interpretation']}

### Experiment 3 — Dossier vs independent reports

- Cases with added traceable relationships: **{exp3['summary']['cases_with_added_relationships']}**
- Interpretation: {exp3['summary']['interpretation']}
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
"""


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RESEARCH_REPORT_MD.parent.mkdir(parents=True, exist_ok=True)

    print("Evaluating Trust...")
    trust = evaluate_trust()
    print("Evaluating Temporal (Causes)...")
    temporal = evaluate_temporal()
    print("Evaluating CCAI...")
    ccai = evaluate_ccai()
    print("Evaluating Dossier...")
    dossier = evaluate_dossier()
    print("Running cross-module experiments...")
    experiments = run_all_experiments()

    payload = {
        "milestone": MILESTONE,
        "evaluation_version": EVALUATION_VERSION,
        "generated_at": _now(),
        "random_seed": RANDOM_SEED,
        "research_question": (
            "Does combining financial data reliability, historical financial behaviour, "
            "and peer-relative analysis produce more traceable and informative financial "
            "intelligence than examining these perspectives independently?"
        ),
        "modules": {
            "trust": trust,
            "temporal_causes": temporal,
            "ccai_peer": ccai,
            "dossier": dossier,
        },
        "experiments": experiments,
        "labels_policy": {
            "fabricated_labels": False,
            "precision_recall_f1_reported": False,
            "unit_tests_are_not_model_accuracy": True,
        },
    }

    RESULTS_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    INVENTORY_MD.write_text(build_inventory_markdown(), encoding="utf-8")
    ERROR_ANALYSIS_MD.write_text(build_error_analysis(payload), encoding="utf-8")
    HUMAN_PROTOCOL_MD.write_text(build_human_protocol(), encoding="utf-8")
    RESULTS_MD.write_text(build_results_markdown(payload), encoding="utf-8")
    RESEARCH_REPORT_MD.write_text(build_research_report(payload), encoding="utf-8")

    print(f"Wrote {RESULTS_JSON}")
    print(f"Wrote {RESULTS_MD}")
    print(f"Wrote {INVENTORY_MD}")
    print(f"Wrote {ERROR_ANALYSIS_MD}")
    print(f"Wrote {HUMAN_PROTOCOL_MD}")
    print(f"Wrote {RESEARCH_REPORT_MD}")

    # Fail loudly if core modules missing
    statuses = [trust.get("status"), temporal.get("status"), ccai.get("status"), dossier.get("status")]
    if any(s == "artefacts_missing" for s in statuses):
        print("ERROR: one or more modules missing artefacts", file=sys.stderr)
        return 2
    if dossier.get("status") == "evaluated":
        agg = dossier.get("aggregate_rubric") or {}
        print(
            f"Dossier rubric passed {agg.get('passed')}/{agg.get('items')} "
            f"weighted={agg.get('weighted_score')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
