#!/usr/bin/env python3
"""
Phase 8 — Cross-statement financial inconsistency detection.

Reads Phase 6 canonical observations (read-only). Does not modify Phase 4–7
outputs or the Next.js application.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from cross_statement.engine import run_detection  # noqa: E402
from cross_statement.rules import RULES  # noqa: E402
from cross_statement.synthetic import run_synthetic_tests, synthetic_summary  # noqa: E402
from cross_statement.visualize import generate_all_figures  # noqa: E402

PHASE6 = ROOT / "data" / "processed" / "phase6"
OUT = ROOT / "data" / "processed" / "phase8"
FIG = OUT / "figures"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow(row)


def write_methodology(path: Path) -> None:
    lines = [
        "# Phase 8 Methodology — Cross-Statement Inconsistency Detection",
        "",
        f"Generated (UTC): `{utc_now()}`",
        "",
        "## Research framing",
        "",
        "Module: **Cross-Company Financial Anomaly Intelligence**  ",
        "Parent direction: AI-Powered Trustworthy Financial Intelligence",
        "",
        "Phase 8 identifies **unusual relationships across financial statements**.  ",
        "It does **not** classify fraud, misconduct, or distress.",
        "",
        "## Independence from Phase 7",
        "",
        "Phase 7 peer-relative scores are **not** merged into Phase 8 rule scores.  ",
        "Both experiments remain independently reproducible from Phase 6 inputs.",
        "",
        "## Authoritative inputs (read-only)",
        "",
        "- `data/processed/phase6/financial_observations.csv`",
        "- Supporting Phase 6 docs (`ratio_formulas.md`, quality report)",
        "",
        "## Comparability rules",
        "",
        "Primary experiments use:",
        "- `period_designation = current`",
        "- `currency = PKR`",
        "- `availability_status = available` (absolute PKR analysis values)",
        "- Exact `reporting_basis` match for current vs prior-year comparisons",
        "",
        "Never mixed: separate/unconsolidated/consolidated; currencies; units; "
        "current vs comparative as independent firm-years.",
        "",
        "## Rules",
        "",
    ]
    for rule in RULES:
        lines.append(
            f"### {rule.rule_id} — {rule.rule_name}\n\n"
            f"- Statements: {rule.statements}\n"
            f"- Required: {', '.join(rule.required_metrics)}\n"
            f"- Optional: {', '.join(rule.optional_metrics) or 'none'}\n"
            f"- Logic: {rule.description}\n"
        )
    lines.extend(
        [
            "## Threshold summary",
            "",
            "- **R1**: PAT growth ≥ +20% with OCF growth ≤ −20% (or reverse); "
            "larger opposite moves (|g|≥35%) escalate severity.",
            "- **R2**: Receivables growth ≥ 30% and growth gap vs revenue ≥ 25% "
            "(≥50% gap escalates).",
            "- **R3**: Inventory growth ≥ 30% and growth gap vs COS ≥ 25% "
            "(≥50% gap escalates).",
            "- **R4**: Borrowings vs finance-cost opposite moves with 20–40% thresholds; "
            "total borrowings = ST + LT when available.",
            "- **R5**: Capex present but Phase 6 lacks PPE/depreciation/disposals → "
            "`insufficient_evidence` (no fabricated PPE).",
            "- **R6**: `|Assets − (Liabilities + Equity)|` beyond abs PKR 1,000 and 0.5% relative "
            "tolerance; ≥2% relative → detected.",
            "",
            "Zero / near-zero denominators and missing priors yield insufficient evidence, "
            "not ordinary ratios.",
            "",
            "## Evidence and explanations",
            "",
            "Deterministic templates cite metric values, growth/ratios, detection condition, "
            "and PDF path/page provenance from Phase 6 observations. No LLM generation.",
            "",
            "## Synthetic tests",
            "",
            "Controlled numeric cases for clear flags, normal movement, missing inputs, "
            "zero denominators, rounding, and PPE absence — stored separately.",
            "",
            "## Outputs",
            "",
            "`data/processed/phase8/` via `scripts/run_phase8_cross_statement.py` "
            "and `scripts/cross_statement/`.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def write_evaluation(
    path: Path,
    *,
    results: list[dict[str, str]],
    exclusions: list[dict[str, str]],
    keys: list[tuple[str, int, str]],
    synthetic_rows: list[dict[str, str]],
    figure_paths: list[str],
) -> None:
    companies = sorted({k[0] for k in keys})
    years = sorted({k[1] for k in keys})
    flagged = [
        r
        for r in results
        if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
    ]
    syn = synthetic_summary(synthetic_rows)

    # Provenance check on flagged
    with_pages = sum(1 for r in flagged if r.get("source_pdf_page_references"))
    with_paths = sum(1 for r in flagged if r.get("source_pdf_relative_paths"))

    lines = [
        "# Phase 8 Evaluation Report",
        "",
        f"Generated (UTC): `{utc_now()}`",
        "",
        "## Real-company scope",
        "",
        f"- Companies with evaluable available inputs: **{len(companies)}**",
        f"- Companies: `{', '.join(companies)}`",
        f"- Financial years: **{', '.join(str(y) for y in years)}**",
        f"- Company–year–basis cells: **{len(keys)}**",
        f"- Result rows (all rules): **{len(results)}**",
        f"- Potential/detected flags: **{len(flagged)}**",
        "",
        "## Per-rule outcomes",
        "",
        "| Rule | Attempted | Potential | Detected | Insufficient/Not evaluated | Not flagged |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for rule in RULES:
        subset = [r for r in results if r["rule_id"] == rule.rule_id]
        c = Counter(r["detection_status"] for r in subset)
        lines.append(
            f"| {rule.rule_id} | {len(subset)} | "
            f"{c.get('potential_inconsistency', 0)} | {c.get('detected_inconsistency', 0)} | "
            f"{c.get('insufficient_evidence', 0) + c.get('not_evaluated', 0)} | "
            f"{c.get('not_flagged', 0)} |"
        )

    lines.extend(
        [
            "",
            "## Exclusions",
            "",
            f"- Missing-required-metric exclusions logged: **{len(exclusions)}**",
            "",
        ]
    )
    for reason, n in Counter(r["exclusion_reason"] for r in exclusions).most_common(12):
        lines.append(f"- {reason}: {n}")

    lines.extend(
        [
            "",
            "## Evidence / PDF provenance (flagged rows)",
            "",
            f"- Flagged with page references: **{with_pages}/{len(flagged)}**",
            f"- Flagged with PDF paths: **{with_paths}/{len(flagged)}**",
            "",
            "Page references are inherited from Phase 6 observation provenance "
            "(1-based PDF indices). Accuracy depends on Phase 5 page finding.",
            "",
            "## Synthetic tests",
            "",
            f"- Tests: {syn['tests']}",
            f"- Pass: {syn['pass']}",
            f"- Fail: {syn['fail']}",
            "",
            "Synthetic outcomes validate rule mechanics only — not real-world precision/recall.",
            "",
            "## Historical coverage",
            "",
        ]
    )
    hist = Counter(r["historical_coverage"] for r in results)
    for k, n in sorted(hist.items()):
        lines.append(f"- {k}: {n}")

    lines.extend(
        [
            "",
            "## Visualizations",
            "",
        ]
    )
    for fp in figure_paths:
        lines.append(f"- `{fp}`")

    proceed = (
        len(companies) >= 10
        and len(flagged) >= 1
        and syn["pass"] >= max(1, int(0.8 * syn["tests"]))
        and with_pages == len(flagged)
    )
    lines.extend(
        [
            "",
            "## Known methodological limitations",
            "",
            "1. Flags are relationship unusualness signals, not fraud labels.",
            "2. R5 cannot be fully tested: Phase 6 has no PPE/depreciation/disposal metrics.",
            "3. Growth rules need prior-year same-basis observations; first years are limited.",
            "4. Interest-rate regimes and seasonality are not modeled explicitly.",
            "5. Balance-sheet identity breaches may reflect extraction/unit issues.",
            "6. No independently reviewed ground-truth inconsistency labels → no P/R/F1 claims.",
            "7. Phase 7 peer scores intentionally not fused into Phase 8 detections.",
            "",
            "## Recommendation for Phase 9",
            "",
        ]
    )
    if proceed:
        lines.append(
            "**Yes — results justify proceeding to Phase 9** for packaging trustworthy "
            "investigation briefs / report generation, provided Phase 9 preserves provenance, "
            "keeps peer-relative and cross-statement experiments separable, and continues to "
            "avoid fraud classification language. "
            f"Evidence: {len(companies)} companies across FY{years[0]}–FY{years[-1]}; "
            f"{len(flagged)} potential/detected flags with PDF page provenance; "
            f"synthetic checks {syn['pass']}/{syn['tests']} passed."
        )
    else:
        lines.append(
            "**Not yet** — expand metric coverage (especially PPE for R5) or resolve "
            "provenance gaps before Phase 9 packaging."
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    observations = read_csv(PHASE6 / "financial_observations.csv")
    detection = run_detection(observations)
    synthetic_rows = run_synthetic_tests()

    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    write_csv(OUT / "cross_statement_results.csv", detection["results"])
    write_csv(OUT / "cross_statement_summary.csv", detection["summary_rows"])
    write_csv(OUT / "cross_statement_comparison_dataset.csv", detection["comparison_rows"])
    write_csv(OUT / "cross_statement_exclusions.csv", detection["exclusions"])
    write_csv(OUT / "synthetic_test_results.csv", synthetic_rows)

    figure_paths = generate_all_figures(detection["results"], synthetic_rows, FIG)
    write_methodology(OUT / "phase8_methodology.md")
    write_evaluation(
        OUT / "phase8_evaluation_report.md",
        results=detection["results"],
        exclusions=detection["exclusions"],
        keys=detection["indexed_keys"],
        synthetic_rows=synthetic_rows,
        figure_paths=figure_paths,
    )

    flagged = [
        r
        for r in detection["results"]
        if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
    ]
    syn = synthetic_summary(synthetic_rows)
    companies = sorted({k[0] for k in detection["indexed_keys"]})
    print("Phase 8 complete:", OUT)
    print(
        {
            "companies": len(companies),
            "years": sorted({k[1] for k in detection["indexed_keys"]}),
            "results": len(detection["results"]),
            "flagged": len(flagged),
            "exclusions": len(detection["exclusions"]),
            "synthetic": f"{syn['pass']}/{syn['tests']}",
            "figures": len(figure_paths),
        }
    )
    for rule in RULES:
        subset = [r for r in detection["results"] if r["rule_id"] == rule.rule_id]
        flags = [
            r
            for r in subset
            if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
        ]
        print(rule.rule_id, "attempted", len(subset), "flagged", len(flags))


if __name__ == "__main__":
    main()
