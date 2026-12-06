#!/usr/bin/env python3
"""
Phase 7 — Peer-relative financial anomaly detection.

Reads Phase 6 canonical CSVs (read-only) and writes outputs under
data/processed/phase7/ without modifying Phase 4/5/6 or the Next.js app.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from peer_anomaly.comparability import DEFAULT_MIN_PEER_GROUP_SIZE  # noqa: E402
from peer_anomaly.detect import run_peer_detection  # noqa: E402
from peer_anomaly.statistics import (  # noqa: E402
    IQR_MULTIPLIER,
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
)
from peer_anomaly.synthetic import run_synthetic_tests, synthetic_summary  # noqa: E402
from peer_anomaly.visualize import generate_all_figures  # noqa: E402

PHASE6 = ROOT / "data" / "processed" / "phase6"
OUT = ROOT / "data" / "processed" / "phase7"
FIG = OUT / "figures"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def sensitivity_by_min_n(
    ratio_rows: list[dict[str, str]],
    observations: list[dict[str, str]],
    temporal_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    rows = []
    for n in (3, 4, 5):
        out = run_peer_detection(
            ratio_rows,
            observations,
            temporal_rows,
            min_peer_group_size=n,
        )
        anomalies = [r for r in out["results"] if r.get("is_anomaly") == "yes"]
        rows.append(
            {
                "min_peer_group_size": str(n),
                "comparable_groups": str(len(out["groups"])),
                "observations_scored": str(len(out["results"])),
                "anomalies": str(len(anomalies)),
                "companies_evaluated": str(len({r["company_id"] for r in out["results"]})),
            }
        )
    return rows


def write_methodology(path: Path) -> None:
    text = f"""# Phase 7 Methodology — Peer-Relative Financial Anomaly Detection

Generated (UTC): `{utc_now()}`

## Research framing

Module: **Cross-Company Financial Anomaly Intelligence**  
Parent direction: AI-Powered Trustworthy Financial Intelligence  

This phase identifies **peer-relative statistical unusualness**.  
It does **not** classify fraud, misconduct, or distress.

## Authoritative inputs (read-only)

- `data/processed/phase6/financial_ratios.csv`
- `data/processed/phase6/financial_observations.csv`
- `data/processed/phase6/temporal_metrics.csv`
- `data/processed/phase6/peer_groups.csv`
- `data/processed/phase6/ratio_formulas.md`

Phase 4 / Phase 5 / Phase 6 files are not modified.

## Peer comparability rules

A firm-year ratio enters a peer group only when all of the following match:

1. `peer_sector` (`cement` or `textile_composite`)
2. `financial_year`
3. `reporting_basis` (`separate` / `unconsolidated` / `consolidated`) — never mixed
4. `currency` = `PKR`
5. `ratio_name` (controlled vocabulary)
6. `period_designation` = `current`
7. `calculation_status` = `available` with parseable `ratio_value`

Excluded by design:

- Comparative observation rows as independent firm-years
- Unavailable / unit-unknown / imputed ratios
- Peer groups smaller than the configured minimum

### Minimum peer-group size

Primary threshold: **n ≥ {DEFAULT_MIN_PEER_GROUP_SIZE}** (full group including the focal firm).

Rationale: Phase 6 available-ratio panels yield many groups of size 4–5; n≥5 would discard too many cement/textile cells, while n=3 is unstable for MAD/IQR.

Detection scores use **leave-one-out** peers (focal firm excluded from mean/median/MAD/IQR fences).

## Statistical methods

| Method | Definition | Flag rule |
| --- | --- | --- |
| Z-score | `(x - mean) / sample_stdev` on leave-one-out peers | `|z| ≥ {Z_SCORE_THRESHOLD}` |
| Modified Z-score | `0.6745 * (x - median) / MAD` | `|Mz| ≥ {MODIFIED_Z_THRESHOLD}` (Iglewicz & Hoaglin) |
| IQR | fences `Q1 - {IQR_MULTIPLIER}*IQR`, `Q3 + {IQR_MULTIPLIER}*IQR` | outside fences |

### Zero-dispersion handling

- If MAD = 0, modified Z-score is **not** computed.
- If sample stdev = 0, classic Z-score is **not** computed.
- If dispersion is zero and IQR fences are non-informative, status = `unreliable_peer_dispersion` and no anomaly claim is made solely from collapsed dispersion.

## Metrics evaluated

Profitability: gross / operating / net profit margins  
Liquidity: current ratio, quick ratio  
Leverage: debt-to-equity  
Efficiency: asset turnover  
Cash flow: operating cash flow to net profit  

Missing ratios are excluded, never replaced with zero.

## Historical context

`temporal_metrics.csv` YoY percent changes for ratio **input metrics** are attached as supplementary context columns.  
They are **not** used as the peer-anomaly decision in Phase 7.

## Explainability

Each scored row includes a deterministic textual explanation covering metric, value, peer median, deviation, direction, methods, peer tickers, and PDF path/page provenance. No LLM text generation is used.

## Synthetic tests

Controlled numeric peer panels with known outliers are scored separately (`synthetic_test_results.csv`).  
Synthetic outcomes are never mixed into `peer_anomaly_results.csv`.

## Outputs

Directory: `data/processed/phase7/`

Reusable code: `scripts/peer_anomaly/` and `scripts/run_phase7_peer_anomaly.py`
"""
    path.write_text(text, encoding="utf-8")


def write_evaluation(
    path: Path,
    *,
    results: list[dict[str, str]],
    groups_n: int,
    exclusions: list[dict[str, str]],
    synthetic_rows: list[dict[str, str]],
    sensitivity: list[dict[str, str]],
    figure_paths: list[str],
) -> None:
    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    companies = sorted({r["company_id"] for r in results})
    syn = synthetic_summary(synthetic_rows)
    method_flags = Counter()
    for r in anomalies:
        for m in (r.get("methods_flagged") or "").split(";"):
            if m and m != "none":
                method_flags[m] += 1
    agreement = Counter(r.get("method_agreement_count") for r in anomalies)
    excl = Counter(r["exclusion_reason"] for r in exclusions)

    lines = [
        "# Phase 7 Evaluation Report",
        "",
        f"Generated (UTC): `{utc_now()}`",
        "",
        "## Experimental scope (real companies)",
        "",
        f"- Companies evaluated: **{len(companies)}** (`{', '.join(companies)}`)",
        f"- Comparable peer groups (n≥{DEFAULT_MIN_PEER_GROUP_SIZE}): **{groups_n}**",
        f"- Firm-year-metric observations scored: **{len(results)}**",
        f"- Anomalies flagged (`is_anomaly=yes`): **{len(anomalies)}**",
        "",
        "### Anomalies by method flag (a row may contribute to multiple methods)",
        "",
    ]
    for k, v in sorted(method_flags.items()):
        lines.append(f"- {k}: {v}")
    lines.extend(["", "### Method agreement among anomalies", ""])
    for k, v in sorted(agreement.items(), key=lambda kv: kv[0] or ""):
        lines.append(f"- methods_agreeing={k}: {v}")

    lines.extend(
        [
            "",
            "## Peer-group size sensitivity",
            "",
            "| min_n | groups | scored | anomalies | companies |",
            "| ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for r in sensitivity:
        lines.append(
            f"| {r['min_peer_group_size']} | {r['comparable_groups']} | "
            f"{r['observations_scored']} | {r['anomalies']} | {r['companies_evaluated']} |"
        )

    lines.extend(
        [
            "",
            "## Exclusions",
            "",
            f"- Total excluded ratio rows / membership attempts: **{len(exclusions)}**",
            "",
        ]
    )
    for reason, count in excl.most_common(15):
        lines.append(f"- {reason}: {count}")

    lines.extend(
        [
            "",
            "## Synthetic test performance (separate partition)",
            "",
            f"- Tests: {syn['tests']}",
            f"- Pass: {syn['pass']}",
            f"- Fail: {syn['fail']}",
            "",
            "Synthetic tests verify detector mechanics on controlled numeric panels. "
            "They are **not** estimates of precision/recall on real PSX observations "
            "(no independently reviewed ground-truth anomaly labels).",
            "",
            "## False-positive / missing-data risks",
            "",
            "- Small peer panels (especially n=4) increase chance of geometric outliers; "
            f"primary run flagged {len(anomalies)}/{len(results)} scored cells "
            f"({(len(anomalies)/len(results) if results else 0):.1%}) — treat single-method flags cautiously.",
            f"- Multi-method agreement subset (methods≥2): "
            f"{sum(1 for r in anomalies if int(r.get('method_agreement_count') or 0) >= 2)} anomalies.",
            "- Heterogeneous business models within cement/textile still remain after sector filters.",
            "- Debt-to-equity construction can use borrowings sum or total-liabilities fallback "
            "(Phase 6 method) — peer comparisons remain basis-matched but definition risk remains.",
            "- Missing ratios shrink panels; affected firm-years are omitted, not imputed.",
            "- Unit-unknown Phase 6 observations never enter ratio panels.",
            "",
            "## Visualizations",
            "",
        ]
    )
    for fp in figure_paths:
        lines.append(f"- `{fp}`")

    # Proceed-to-Phase-8 recommendation based on evidence, not mere execution
    proceed = (
        len(companies) >= 10
        and groups_n >= 30
        and syn["pass"] >= max(1, int(0.75 * syn["tests"]))
        and len(results) > 0
    )
    lines.extend(
        [
            "",
            "## Known methodological limitations",
            "",
            "1. Statistical unusualness ≠ fraud or accounting irregularity.",
            "2. No cross-statement consistency checks yet (deferred).",
            "3. Leave-one-out on small n remains noisy.",
            "4. Consolidated vs separate panels are separate experiments; coverage differs by issuer labeling.",
            "5. Temporal context is descriptive only in Phase 7.",
            "6. ANL FY2023–FY2025 remain absent from inputs due to Phase 5 extraction gaps.",
            "",
            "## Recommendation for Phase 8",
            "",
        ]
    )
    if proceed:
        lines.append(
            "**Yes — results justify proceeding to Phase 8** for explanation packaging / "
            "trustworthy reporting workflows, provided Phase 8 continues to treat outputs as "
            "peer-relative signals with provenance — not fraud labels. "
            f"Evidence: {len(companies)} companies scored across {groups_n} comparable groups; "
            f"synthetic detector checks {syn['pass']}/{syn['tests']} passed; "
            f"{len(anomalies)} real peer-relative flags available for qualitative review."
        )
    else:
        lines.append(
            "**Not yet** — expand peer coverage, raise data completeness, or retune thresholds "
            "before Phase 8 packaging."
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ratios = read_csv(PHASE6 / "financial_ratios.csv")
    observations = read_csv(PHASE6 / "financial_observations.csv")
    temporal = read_csv(PHASE6 / "temporal_metrics.csv")

    # Guard: Phase 6 must remain untouched (read-only open above).
    assert (PHASE6 / "financial_ratios.csv").exists()

    sensitivity = sensitivity_by_min_n(ratios, observations, temporal)

    detection = run_peer_detection(
        ratios,
        observations,
        temporal,
        min_peer_group_size=DEFAULT_MIN_PEER_GROUP_SIZE,
    )
    synthetic_rows = run_synthetic_tests()

    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    write_csv(OUT / "peer_anomaly_results.csv", detection["results"])
    write_csv(OUT / "peer_anomaly_summary.csv", detection["summary_rows"])
    write_csv(OUT / "peer_comparison_dataset.csv", detection["comparison_rows"])
    write_csv(OUT / "peer_exclusions.csv", detection["exclusions"])
    write_csv(OUT / "synthetic_test_results.csv", synthetic_rows)
    write_csv(OUT / "peer_size_sensitivity.csv", sensitivity)

    figure_paths = generate_all_figures(
        detection["results"],
        detection["comparison_rows"],
        synthetic_rows,
        FIG,
    )

    write_methodology(OUT / "phase7_methodology.md")
    write_evaluation(
        OUT / "phase7_evaluation_report.md",
        results=detection["results"],
        groups_n=len(detection["groups"]),
        exclusions=detection["exclusions"],
        synthetic_rows=synthetic_rows,
        sensitivity=sensitivity,
        figure_paths=figure_paths,
    )

    anomalies = [r for r in detection["results"] if r.get("is_anomaly") == "yes"]
    syn = synthetic_summary(synthetic_rows)
    print("Phase 7 complete:", OUT)
    print(
        {
            "companies_evaluated": len({r["company_id"] for r in detection["results"]}),
            "peer_groups": len(detection["groups"]),
            "scored": len(detection["results"]),
            "anomalies": len(anomalies),
            "exclusions": len(detection["exclusions"]),
            "synthetic_pass": f"{syn['pass']}/{syn['tests']}",
            "figures": len(figure_paths),
        }
    )


if __name__ == "__main__":
    main()
