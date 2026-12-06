#!/usr/bin/env python3
"""
Phase 13 — Cross-Company Financial Anomaly Intelligence.

Uses expanded observations + canonical Phase 12B readiness gates.
Reuses Phase 7 peer, Phase 8 cross, Phase 9 evidence infrastructure.
Adds historical YoY anomaly detection.

Writes only to data/processed/phase13/. Does not modify UI, Phase 4–12, or reconciliation.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phase13.attribution import build_attribution_rows, build_contribution_summary  # noqa: E402
from phase13.cross import run_phase13_cross  # noqa: E402
from phase13.eligibility import load_canonical_eligibility  # noqa: E402
from phase13.explain import run_phase13_explanations  # noqa: E402
from phase13.historical import run_phase13_historical  # noqa: E402
from phase13.io_util import read_csv, write_csv  # noqa: E402
from phase13.peer import run_phase13_peer  # noqa: E402
from phase13.prepare_inputs import prepare_derived_inputs  # noqa: E402
from phase13.validate import run_validations  # noqa: E402

OUT = ROOT / "data" / "processed" / "phase13"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    started = utc_now()

    eligibility = load_canonical_eligibility(ROOT)
    derived = prepare_derived_inputs(ROOT)

    observations = read_csv(derived["observations"])
    ratios = read_csv(derived["ratios"])
    temporal = read_csv(derived["temporal"])

    # --- Peer ---
    peer = run_phase13_peer(
        ratio_rows=ratios,
        observations=observations,
        temporal_rows=temporal,
        eligibility=eligibility,
    )
    write_csv(OUT / "peer_anomaly_results.csv", peer["results"])
    write_csv(OUT / "peer_comparison_dataset.csv", peer["comparison_rows"])
    write_csv(OUT / "peer_exclusions.csv", peer["exclusions"])
    write_csv(OUT / "peer_eligibility_exclusions.csv", peer["eligibility_exclusions"])
    write_csv(OUT / "peer_summary.csv", peer["summary_rows"])

    # --- Cross ---
    cross = run_phase13_cross(observations=observations, eligibility=eligibility)
    write_csv(OUT / "cross_statement_results.csv", cross["results"])
    write_csv(OUT / "cross_statement_comparison.csv", cross["comparison_rows"])
    write_csv(OUT / "cross_statement_exclusions.csv", cross["exclusions"])
    write_csv(OUT / "cross_eligibility_exclusions.csv", cross["eligibility_exclusions"])
    write_csv(OUT / "cross_unavailable_indicators.csv", cross["unavailable_indicators"])
    write_csv(OUT / "cross_statement_summary.csv", cross["summary_rows"])

    # --- Historical ---
    hist = run_phase13_historical(
        temporal_rows=temporal,
        observations=observations,
        eligibility=eligibility,
    )
    write_csv(OUT / "historical_anomaly_results.csv", hist["results"])
    write_csv(OUT / "historical_anomalies.csv", hist["anomalies"])
    write_csv(OUT / "historical_exclusions.csv", hist["exclusions"])
    write_csv(OUT / "historical_eligibility_exclusions.csv", hist["eligibility_exclusions"])

    # --- Attribution ---
    attr = build_attribution_rows(
        peer_results=peer["results"],
        cross_flagged=cross["flagged_results"],
        hist_anomalies=hist["anomalies"],
    )
    write_csv(OUT / "indicator_attribution.csv", attr)
    write_csv(OUT / "indicator_contribution_summary.csv", build_contribution_summary(attr))

    # --- Explanations ---
    explain = run_phase13_explanations(
        observations=observations,
        ratios=ratios,
        peer_results=peer["results"],
        cross_results=cross["results"],
        hist_anomalies=hist["anomalies"],
        eligibility=eligibility,
    )
    write_csv(OUT / "unified_findings.csv", explain["unified_findings"])
    write_csv(OUT / "finding_evidence.csv", explain["finding_evidence"])
    write_csv(OUT / "finding_relationships.csv", explain["finding_relationships"])
    write_csv(OUT / "explanations.csv", explain["explanations"])
    write_csv(
        OUT / "company_year_explanation_summary.csv",
        explain["company_year_explanation_summary"],
    )
    write_csv(OUT / "explanation_exclusions.csv", explain["explanation_exclusions"])

    # --- Validation ---
    checks = run_validations(
        eligibility=eligibility,
        peer=peer,
        cross=cross,
        hist=hist,
        explain=explain,
        attr_rows=attr,
    )
    write_csv(OUT / "validation_checks.csv", checks)

    # Combined eligibility exclusion log
    all_elig = (
        peer["eligibility_exclusions"]
        + cross["eligibility_exclusions"]
        + hist["eligibility_exclusions"]
    )
    write_csv(OUT / "eligibility_exclusions_all.csv", all_elig)

    # Source integrity (read-only confirmation)
    sources = [
        ROOT / "data/processed/expanded/financial_observations.csv",
        ROOT / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv",
    ]
    integrity = [
        {
            "path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256(p),
            "bytes": str(p.stat().st_size),
        }
        for p in sources
    ]
    write_csv(OUT / "source_integrity_hashes.csv", integrity)

    failed = [c for c in checks if c["status"] != "pass"]
    summary = {
        "generated_utc": started,
        "finished_utc": utc_now(),
        "canonical_companies": len(eligibility),
        "peer": {
            "eligible": len(peer["eligible_company_ids"]),
            "evaluated": peer["evaluated_company_ids"],
            "anomaly_count": peer["anomaly_count"],
            "anomaly_companies": peer["anomaly_company_ids"],
            "scored_rows": len(peer["results"]),
        },
        "cross": {
            "eligible": len(cross["eligible_company_ids"]),
            "evaluated": cross["evaluated_company_ids"],
            "flagged_count": cross["flagged_count"],
            "flagged_companies": cross["flagged_company_ids"],
            "result_rows": len(cross["results"]),
            "r5_status_counts": dict(
                Counter(
                    r.get("detection_status")
                    for r in cross["results"]
                    if r.get("rule_id") == "R5"
                )
            ),
        },
        "historical": {
            "eligible": len(hist["eligible_company_ids"]),
            "evaluated": hist["evaluated_company_ids"],
            "anomaly_count": hist["anomaly_count"],
            "anomaly_companies": hist["anomaly_company_ids"],
            "scored_rows": len(hist["results"]),
            "config": hist["config"],
        },
        "explanations": explain["meta"],
        "attribution_rows": len(attr),
        "validation_failed": [c["check_name"] for c in failed],
        "validation_pass_count": sum(1 for c in checks if c["status"] == "pass"),
        "validation_fail_count": len(failed),
    }
    (OUT / "phase13_run_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    methodology = f"""# Phase 13 Methodology — Cross-Company Financial Anomaly Intelligence

Generated (UTC): `{utc_now()}`

## Inputs (read-only)

- Expanded observations: `data/processed/expanded/financial_observations.csv`
- Canonical readiness: `data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`
- Derived ratios/temporal (Phase 13 only): `data/processed/phase13/derived/`

## Eligibility gates

Each detector enforces its canonical participation flag independently.
Blocked companies are logged in `*_eligibility_exclusions.csv` and never scored.

## Peer-relative

Reuses `scripts/peer_anomaly` (Z / modified-Z / IQR, leave-one-out).
`allowed_peer_sectors=None` so all industries may form groups; groups remain
industry×year×basis×ratio×currency. Minimum group size = 4.

## Cross-statement

Reuses `scripts/cross_statement` R1–R6.
R5 fixed: PPE/depreciation/disposals recorded as unavailable; proxy rule compares
capex YoY vs total_assets YoY on the same basis.

## Historical

New detector on consecutive-year temporal percent changes.
Industry×metric×basis change pools; LOO Z/mod-Z/IQR; |Δ|≥20% floor;
requires multi-method agreement or modified-z for anomaly claim.

## Explanations

Reuses Phase 9 evidence retrieval/templates; extends with historical findings.
Page references copied from observation provenance only — never invented.
Verification status: automated provenance only (no visual PDF audit).

## Non-goals

Not fraud classification. Not investment advice. UI/Enterprise unchanged.
"""
    (OUT / "phase13_methodology.md").write_text(methodology, encoding="utf-8")

    report = f"""# Phase 13 Evaluation Report

Generated (UTC): `{utc_now()}`

## Coverage

| Detector | Eligible (canonical) | Companies evaluated | Findings |
| --- | ---: | ---: | ---: |
| Peer | {len(peer['eligible_company_ids'])} | {len(peer['evaluated_company_ids'])} | {peer['anomaly_count']} |
| Cross | {len(cross['eligible_company_ids'])} | {len(cross['evaluated_company_ids'])} | {cross['flagged_count']} |
| Historical | {len(hist['eligible_company_ids'])} | {len(hist['evaluated_company_ids'])} | {hist['anomaly_count']} |

### Companies evaluated

- Peer: {', '.join(peer['evaluated_company_ids']) or '—'}
- Cross: {', '.join(cross['evaluated_company_ids']) or '—'}
- Historical: {', '.join(hist['evaluated_company_ids']) or '—'}

## Evidence

- Evidence rows: {explain['meta']['evidence_rows']}
- With PDF page: {explain['meta']['evidence_rows_with_pdf_page']}
- Unified findings: {len(explain['unified_findings'])}

## Validation

Pass: {summary['validation_pass_count']} / Fail: {summary['validation_fail_count']}
Failed checks: {', '.join(summary['validation_failed']) or 'none'}

## R5 status counts

{json.dumps(summary['cross']['r5_status_counts'], indent=2)}

## Limitations

- Small peer/change pools remain statistically fragile.
- R5 is a capex–assets proxy; PPE roll-forward still unavailable.
- PDF pages are not visually verified.
- Expanded ratio availability still limited outside cement/textile for some firms.
"""
    (OUT / "phase13_evaluation_report.md").write_text(report, encoding="utf-8")

    print("Phase 13 complete →", OUT)
    print("Peer anomalies:", peer["anomaly_count"], "cos", peer["evaluated_company_ids"])
    print("Cross flags:", cross["flagged_count"], "cos", cross["evaluated_company_ids"])
    print("Hist anomalies:", hist["anomaly_count"], "cos", hist["evaluated_company_ids"])
    print("Evidence rows:", explain["meta"]["evidence_rows"])
    print("Validation:", summary["validation_pass_count"], "pass,", summary["validation_fail_count"], "fail")
    if failed:
        print("FAILED CHECKS:", [c["check_name"] for c in failed])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
