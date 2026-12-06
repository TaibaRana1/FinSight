#!/usr/bin/env python3
"""
Phase 10 — Comprehensive research evaluation (read-only over Phases 6–9).

Writes only under data/processed/phase10/. Does not modify Phase 4–9 outputs,
annual reports, FinSight-Fraud-Detection-System, or the Next.js app.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phase10_eval.common import read_csv, write_csv  # noqa: E402
from phase10_eval.experiment_a import run_experiment_a  # noqa: E402
from phase10_eval.experiment_b import run_experiment_b  # noqa: E402
from phase10_eval.experiment_c import run_experiment_c  # noqa: E402
from phase10_eval.experiment_d import run_experiment_d  # noqa: E402
from phase10_eval.experiment_e import run_experiment_e  # noqa: E402
from phase10_eval.visualize import generate_figures  # noqa: E402

OUT = ROOT / "data" / "processed" / "phase10"
FIG = OUT / "figures"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_methodology(path: Path) -> None:
    path.write_text(
        f"""# Phase 10 Methodology — Research Evaluation

Generated (UTC): `{utc_now()}`

## Framing

Evaluation-only phase for **Cross-Company Financial Anomaly Intelligence**.  
No new detection features; no UI; no fraud labels; no Phase 4–9 overwrites.

## Inputs (read-only)

Phase 6 canonical CSVs; Phase 7–9 result CSVs; Phase 5 quality metadata.

## Experiments

- **A**: Phase 7 peer-size (3–6) and threshold sensitivity; method agreement; Jaccard stability on flagged `company|year|basis|metric` keys.
- **B**: Phase 8 threshold sensitivity (baseline/permissive/strict); historical coverage; basis integrity; R6 identity; R5 data gap.
- **C**: Phase 9 numerical audit, evidence traceability, relationship recomputation, unsupported-claim patterns, completeness rates.
- **D**: Dataset/provenance quality using automated consistency + documented Phase 5 15/16 spot-check (unchanged).
- **E**: Double re-runs of Phase 7/8 engines; source SHA256 integrity; config/environment recording.

## Metrics used

Jaccard similarity, method overlap counts, explanation exact/near-match rate, traceable-evidence rate, hash consistency, coverage percentages.

## Metrics not claimed

Fraud precision/recall/F1/accuracy/ROC-AUC (no ground-truth fraud labels).  
Synthetic tests = software validation only.

## Reproducibility

`python scripts/run_phase10_evaluation.py`
""",
        encoding="utf-8",
    )


def write_evaluation(path: Path, summary: list[dict[str, str]], figures: list[str]) -> None:
    def get(metric: str) -> str:
        for r in summary:
            if r["metric"] == metric:
                return r["value"]
        return "n/a"

    path.write_text(
        f"""# Phase 10 Evaluation Report

Generated (UTC): `{utc_now()}`

## Headline measured results

| Question | Measured result |
| --- | --- |
| Peer detection stability (Jaccard vs n=4) | n3={get('p7_jaccard_vs_n3')}; n5={get('p7_jaccard_vs_n5')}; n6={get('p7_jaccard_vs_n6')} |
| Threshold Jaccard (strict/permissive) | strict={get('p7_jaccard_vs_strict')}; permissive={get('p7_jaccard_vs_permissive')} |
| Baseline multi-method share | {get('p7_multi_method_share')} |
| Phase 8 flag Jaccard baseline↔permissive/strict | {get('p8_jaccard_permissive')} / {get('p8_jaccard_strict')} |
| Explanation numerical match rate | {get('p9_numerical_match_rate')} ({get('p9_numerical_checked')} checked) |
| Evidence support yes rate | {get('p9_evidence_support_yes_rate')} |
| Related pairs programmatically consistent | {get('p9_related_programmatic_consistent')} |
| Unsupported claim issues | {get('p9_claim_issues')} |
| Phase 7/8 double-run reproducibility | {get('repro_p7')}; {get('repro_p8')} |
| Source integrity Phase 6–9 unchanged | {get('source_integrity')} |
| Phase 5 spot-check (historical) | 15/16 (unchanged) |

## Figures

{chr(10).join(f'- `{p}`' for p in figures)}

## Legitimate FYP claims

See final assessment in the agent completion report and `phase10_summary_metrics.csv`.

## Limitations

No fraud ground truth; R5 blocked; relationship labels are concept-map programmatic reviews; page refs are not visual PDF audits; explanation number audit may mark small contextual integers unverifiable.
""",
        encoding="utf-8",
    )


def build_summary(
    *,
    a: dict,
    b: dict,
    c: dict,
    d: dict,
    e: dict,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(metric: str, value: str, detail: str = "") -> None:
        rows.append({"metric": metric, "value": value, "detail": detail})

    # A
    base = next(
        (r for r in a["phase7_robustness_results"] if r["config_id"] == "baseline_primary"),
        None,
    )
    if base:
        add("p7_baseline_flags", base["total_flags"])
        add("p7_baseline_multi_method", base["multi_method_flags"])
        add(
            "p7_multi_method_share",
            f"{int(base['multi_method_flags'])/max(int(base['total_flags']),1):.4f}",
        )
    for r in a["phase7_stability_results"]:
        key = r["other_config"]
        add(f"p7_jaccard_vs_{key.replace('peer_size_', '').replace('permissive_z1_5_mz3_iqr1_5','permissive').replace('strict_z2_5_mz3_5_iqr2','strict_mid').replace('strict_z3_mz3_5_iqr3','strict')}", r["jaccard_overall"], r["comparison_id"])
    # clearer aliases
    for r in a["phase7_stability_results"]:
        if r["other_config"] == "peer_size_n3":
            add("p7_jaccard_vs_n3", r["jaccard_overall"])
        if r["other_config"] == "peer_size_n5":
            add("p7_jaccard_vs_n5", r["jaccard_overall"])
        if r["other_config"] == "peer_size_n6":
            add("p7_jaccard_vs_n6", r["jaccard_overall"])
        if "permissive" in r["other_config"]:
            add("p7_jaccard_vs_permissive", r["jaccard_overall"])
        if r["other_config"] == "strict_z3_mz3_5_iqr3":
            add("p7_jaccard_vs_strict", r["jaccard_overall"])

    # B
    for r in b["phase8_sensitivity_results"]:
        if r["config_id"] == "jaccard_baseline_vs_permissive":
            add("p8_jaccard_permissive", r["flagged_total"], r["not_flagged"])
        if r["config_id"] == "jaccard_baseline_vs_strict":
            add("p8_jaccard_strict", r["flagged_total"], r["not_flagged"])

    # C
    ns = c["phase9_numerical_summary"]
    add("p9_numerical_checked", str(ns["checked"]))
    add("p9_numerical_matched", str(ns["matched"]))
    add("p9_numerical_mismatched", str(ns["mismatched"]))
    add("p9_numerical_unverifiable", str(ns["unverifiable"]))
    rate = (ns["matched"] / ns["checked"]) if ns["checked"] else 0.0
    add("p9_numerical_match_rate", f"{rate:.6f}")

    trace = c["phase9_evidence_traceability_audit"]
    yes = sum(1 for r in trace if r.get("evidence_supports_explanation") == "yes")
    add("p9_evidence_support_yes_rate", f"{yes/len(trace):.6f}" if trace else "0")

    rel = c["phase9_relationship_review"]
    ok = sum(
        1
        for r in rel
        if r["judgment_label"].startswith("correctly_")
    )
    add("p9_related_programmatic_consistent", f"{ok}/{len(rel)}")

    claims = c["phase9_unsupported_claim_audit"]
    issues = sum(1 for r in claims if r.get("issue_found") == "yes")
    add("p9_claim_issues", str(issues))

    # E
    repro = {r["check_id"]: r["result"] for r in e["reproducibility_results"]}
    add("repro_p7", repro.get("phase7_double_run_flag_set_identical", "n/a"))
    add("repro_p8", repro.get("phase8_double_run_flag_set_identical", "n/a"))
    add(
        "repro_p7_matches_stored",
        repro.get("phase7_rerun_matches_stored_flag_keys", "n/a"),
    )
    add(
        "repro_p8_matches_stored",
        repro.get("phase8_rerun_matches_stored_flag_keys", "n/a"),
    )
    unchanged = all(r["unchanged_during_phase10"] == "yes" for r in e["source_integrity_results"])
    add("source_integrity", "yes" if unchanged else "no")

    # Completeness
    cs = c["phase9_completeness_stats"]
    total = max(cs.get("total_individual", 1), 1)
    for k, v in cs.items():
        if k == "total_individual":
            continue
        add(f"p9_completeness_{k}", f"{v/total:.4f}", f"{v}/{total}")

    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    if not (OUT / "phase10_scope_and_schema_report.md").exists():
        raise SystemExit("Missing phase10_scope_and_schema_report.md — create before experiments")

    ratios = read_csv(ROOT / "data/processed/phase6/financial_ratios.csv")
    observations = read_csv(ROOT / "data/processed/phase6/financial_observations.csv")
    temporal = read_csv(ROOT / "data/processed/phase6/temporal_metrics.csv")
    p7 = read_csv(ROOT / "data/processed/phase7/peer_anomaly_results.csv")
    p8 = read_csv(ROOT / "data/processed/phase8/cross_statement_results.csv")
    explanations = read_csv(ROOT / "data/processed/phase9/explanations.csv")
    evidence = read_csv(ROOT / "data/processed/phase9/finding_evidence.csv")
    unified = read_csv(ROOT / "data/processed/phase9/unified_findings.csv")
    relationships = read_csv(ROOT / "data/processed/phase9/finding_relationships.csv")

    print("Running Experiment A...")
    a = run_experiment_a(ratios, observations, temporal)
    print("Running Experiment B...")
    b = run_experiment_b(observations)
    print("Running Experiment C...")
    c = run_experiment_c(
        explanations=explanations,
        evidence=evidence,
        unified=unified,
        relationships=relationships,
        p7=p7,
        p8=p8,
        observations=observations,
    )
    print("Running Experiment D...")
    d = run_experiment_d(ROOT)
    print("Running Experiment E...")
    e = run_experiment_e(ROOT)

    write_csv(OUT / "phase7_robustness_results.csv", a["phase7_robustness_results"])
    write_csv(OUT / "phase7_method_agreement.csv", a["phase7_method_agreement"])
    write_csv(OUT / "phase7_stability_results.csv", a["phase7_stability_results"])
    write_csv(OUT / "phase8_sensitivity_results.csv", b["phase8_sensitivity_results"])
    write_csv(OUT / "phase8_exclusion_analysis.csv", b["phase8_exclusion_analysis"])
    write_csv(OUT / "phase8_r6_identity_detail.csv", b["phase8_r6_identity_detail"])
    write_csv(OUT / "phase9_numerical_accuracy_audit.csv", c["phase9_numerical_accuracy_audit"])
    write_csv(OUT / "phase9_evidence_traceability_audit.csv", c["phase9_evidence_traceability_audit"])
    write_csv(OUT / "phase9_relationship_review.csv", c["phase9_relationship_review"])
    write_csv(OUT / "phase9_unsupported_claim_audit.csv", c["phase9_unsupported_claim_audit"])
    write_csv(OUT / "data_quality_evaluation.csv", d["data_quality_evaluation"])
    write_csv(OUT / "reproducibility_results.csv", e["reproducibility_results"])
    write_csv(OUT / "source_integrity_results.csv", e["source_integrity_results"])

    summary = build_summary(a=a, b=b, c=c, d=d, e=e)
    write_csv(OUT / "phase10_summary_metrics.csv", summary)

    figures = generate_figures(
        robustness=a["phase7_robustness_results"],
        method_agreement=a["phase7_method_agreement"],
        stability=a["phase7_stability_results"],
        p8_sensitivity=b["phase8_sensitivity_results"],
        traceability=c["phase9_evidence_traceability_audit"],
        data_quality=d["data_quality_evaluation"],
        out_dir=FIG,
    )

    write_methodology(OUT / "phase10_methodology.md")
    write_evaluation(OUT / "phase10_evaluation_report.md", summary, figures)

    print("Phase 10 complete:", OUT)
    for r in summary:
        if r["metric"] in {
            "p7_baseline_flags",
            "p7_jaccard_vs_n3",
            "p7_jaccard_vs_n5",
            "p7_jaccard_vs_n6",
            "p7_jaccard_vs_permissive",
            "p7_jaccard_vs_strict",
            "p8_jaccard_permissive",
            "p8_jaccard_strict",
            "p9_numerical_match_rate",
            "p9_evidence_support_yes_rate",
            "p9_related_programmatic_consistent",
            "p9_claim_issues",
            "repro_p7",
            "repro_p8",
            "repro_p7_matches_stored",
            "repro_p8_matches_stored",
            "source_integrity",
        }:
            print(f"  {r['metric']}: {r['value']}")


if __name__ == "__main__":
    main()
