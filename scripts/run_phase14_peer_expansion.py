#!/usr/bin/env python3
"""
Phase 14 — Expand peer-relative anomaly detection.

Writes only to data/processed/phase14/.
Does not overwrite Phase 13 or earlier outputs. Does not modify UI.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phase13.eligibility import load_canonical_eligibility  # noqa: E402
from phase13.io_util import read_csv, write_csv  # noqa: E402
from phase14.peer_expand import compare_to_phase13, run_phase14_peer  # noqa: E402

OUT = ROOT / "data" / "processed" / "phase14"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate(peer: dict, eligibility) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check_name": name, "status": "pass" if ok else "fail", "detail": detail})

    blocked = {cid for cid, e in eligibility.items() if not e.participate_peer_relative}
    eval_ids = set(peer["evaluated_company_ids"])
    anom_ids = set(peer["anomaly_company_ids"])
    check("no_blocked_companies_evaluated", eval_ids.isdisjoint(blocked), str(sorted(eval_ids & blocked)))
    check("no_blocked_companies_anomalies", anom_ids.isdisjoint(blocked), str(sorted(anom_ids & blocked)))
    check("kapco_searl_still_blocked", "KAPCO" not in eval_ids and "SEARL" not in eval_ids, "")
    check("admm_excluded", "ADMM" not in eval_ids, "")
    check(
        "expanded_beyond_phase13_14",
        len(eval_ids) > 14,
        f"evaluated={len(eval_ids)}",
    )
    # primary track must not claim n3 as primary
    bad_primary = [
        r["anomaly_id"]
        for r in peer["results"]
        if r.get("peer_track") == "primary_n4"
        and int(float(r.get("full_group_size_including_self") or 0)) < 4
    ]
    check("primary_track_group_size_ge_4", not bad_primary, str(bad_primary[:5]))
    # extended anomalies must have agreement >= 2
    bad_ext = [
        r["anomaly_id"]
        for r in peer["results"]
        if r.get("is_anomaly") == "yes"
        and r.get("peer_track") == "extended_n3_strict"
        and int(float(r.get("method_agreement_count") or 0)) < 2
    ]
    check("extended_anomalies_multi_method", not bad_ext, str(bad_ext[:5]))
    check("results_nonempty", len(peer["results"]) > 0, str(len(peer["results"])))
    # Newly expected companies from design analysis
    expected_new = {"DGKC", "MLCF", "ACPL", "EFERT", "FATIMA", "FFC", "ATRL", "NRL", "PRL"}
    newly = set(peer["evaluated_company_ids"]) - {
        "ANL",
        "BWCL",
        "CHCC",
        "FCCL",
        "FML",
        "GATM",
        "KML",
        "KOHC",
        "KTML",
        "NCL",
        "NML",
        "PIOC",
        "POWER",
        "SFL",
    }
    check(
        "includes_some_previously_missing_peer_yes",
        len(newly & expected_new) >= 1,
        f"newly={sorted(newly)}",
    )
    return checks


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    eligibility = load_canonical_eligibility(ROOT)

    ratios = read_csv(ROOT / "data/processed/phase13/derived/financial_ratios.csv")
    observations = read_csv(ROOT / "data/processed/expanded/financial_observations.csv")
    temporal = read_csv(ROOT / "data/processed/phase13/derived/temporal_metrics.csv")
    phase13_peer = read_csv(ROOT / "data/processed/phase13/peer_anomaly_results.csv")

    peer = run_phase14_peer(
        ratio_rows=ratios,
        observations=observations,
        temporal_rows=temporal,
        eligibility=eligibility,
    )
    comparison = compare_to_phase13(peer["results"], phase13_peer)
    checks = validate(peer, eligibility)

    write_csv(OUT / "peer_anomaly_results.csv", peer["results"])
    write_csv(OUT / "peer_comparison_dataset.csv", peer["comparison_rows"])
    write_csv(OUT / "peer_exclusions.csv", peer["exclusions"])
    write_csv(OUT / "peer_eligibility_exclusions.csv", peer["eligibility_exclusions"])
    write_csv(OUT / "peer_group_opportunities.csv", peer["opportunity_rows"])
    write_csv(OUT / "peer_summary.csv", peer["summary_rows"])
    write_csv(OUT / "phase13_vs_phase14_comparison.csv", comparison)
    write_csv(OUT / "validation_checks.csv", checks)

    failed = [c for c in checks if c["status"] != "fail"]
    # fix: failed should be status != pass
    failed = [c for c in checks if c["status"] != "pass"]

    summary = {
        "generated_utc": utc_now(),
        "eligible_canonical": peer["eligible_company_ids"],
        "evaluated_companies": peer["evaluated_company_ids"],
        "primary_n4_companies": peer["primary_evaluated_company_ids"],
        "extended_n3_companies": peer["extended_evaluated_company_ids"],
        "anomaly_count": peer["anomaly_count"],
        "anomaly_companies": peer["anomaly_company_ids"],
        "config": peer["config"],
        "phase13_comparison": {r["metric"]: r["value"] for r in comparison},
        "newly_evaluated": next(r["detail"] for r in comparison if r["metric"] == "newly_evaluated_companies"),
        "validation_failed": [c["check_name"] for c in failed],
    }
    (OUT / "phase14_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    methodology = f"""# Phase 14 Methodology — Peer-Relative Detection Expansion

Generated (UTC): `{utc_now()}`

## Objective

Increase companies evaluated by peer-relative anomaly detection beyond Phase 13's
14 cement/textile scorings, **without** mixing industries or fabricating data.

## What changed vs Phase 13

1. **Reporting-basis harmonization (grouping only)**  
   `separate` and `unconsolidated` map to peer key `standalone`.  
   `consolidated` remains isolated. Original basis retained in outputs via
   source ratio fields / notes. This unlocks cement issuers (notably DGKC, MLCF)
   previously stranded in unconsolidated cells of size &lt;4.

2. **Two statistical tracks**  
   - **Primary (n≥4):** identical Phase 7 Z / modified-Z / IQR thresholds.  
   - **Extended (n=3):** same statistics computed, but an anomaly claim requires
     **method agreement ≥ 2** because leave-one-out peers = 2 elevates false-positive risk.

3. **Canonical peer gate unchanged**  
   `participate_peer_relative=no` companies (KAPCO, SEARL, SYS, …) stay excluded.

## What did not change

- Industry boundaries (no cross-industry peers)
- No imputation
- Phase 13 outputs untouched
- UI / Enterprise untouched

## Limitations

- Fertilizer and refinery still cannot form n≥4 cells with the current 3-issuer panels.
- Extended n=3 results must be reported separately from primary n≥4 results.
- Thin ratio coverage still excludes some firm-years even for peer-eligible issuers.
"""
    (OUT / "phase14_methodology.md").write_text(methodology, encoding="utf-8")

    report = f"""# Phase 14 Evaluation Report — Peer Expansion

Generated (UTC): `{utc_now()}`

## Coverage

| Track | Companies evaluated | Anomalies |
| --- | ---: | ---: |
| Any | {len(peer['evaluated_company_ids'])} | {peer['anomaly_count']} |
| Primary n≥4 | {len(peer['primary_evaluated_company_ids'])} | {sum(1 for r in peer['results'] if r.get('is_anomaly')=='yes' and r.get('peer_track')=='primary_n4')} |
| Extended n=3 (strict) | {len(peer['extended_evaluated_company_ids'])} | {sum(1 for r in peer['results'] if r.get('is_anomaly')=='yes' and r.get('peer_track')=='extended_n3_strict')} |

### Companies evaluated

- Primary n≥4: {', '.join(peer['primary_evaluated_company_ids']) or '—'}
- Extended n=3: {', '.join(peer['extended_evaluated_company_ids']) or '—'}

### Newly evaluated vs Phase 13

{summary['newly_evaluated'] or '—'}

## Phase 13 comparison

| Metric | Value |
| --- | --- |
| Phase 13 companies | {summary['phase13_comparison'].get('phase13_companies_evaluated')} |
| Phase 14 companies | {summary['phase13_comparison'].get('phase14_companies_evaluated')} |
| Phase 13 anomalies | {summary['phase13_comparison'].get('phase13_anomaly_count')} |
| Phase 14 anomalies | {summary['phase13_comparison'].get('phase14_anomaly_count')} |

## Validation

Pass: {sum(1 for c in checks if c['status']=='pass')} / Fail: {len(failed)}  
Failed: {', '.join(c['check_name'] for c in failed) or 'none'}
"""
    (OUT / "phase14_evaluation_report.md").write_text(report, encoding="utf-8")

    print("Phase 14 →", OUT)
    print("Evaluated", len(peer["evaluated_company_ids"]), peer["evaluated_company_ids"])
    print("Primary", peer["primary_evaluated_company_ids"])
    print("Extended", peer["extended_evaluated_company_ids"])
    print("New vs P13:", summary["newly_evaluated"])
    print("Anomalies", peer["anomaly_count"])
    print("Validation fail", [c["check_name"] for c in failed])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
