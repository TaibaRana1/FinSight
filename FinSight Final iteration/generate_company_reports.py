"""Generate reports for every eligible company-year in the eligibility registry.

    python generate_company_reports.py              # all eligible (Tier 1-3) company-years
    python generate_company_reports.py NML KTML     # only these tickers
    python generate_company_reports.py --workers 4

Each company-year runs ``pipeline_mid2.py --company T --period P`` in its own process,
so a failure in one run cannot leave state behind for the next, and outputs stay under
data/companies/<T>/<P>/. The SYS FY2025 reference run is not repeated here. Run
``pipeline_mid2.py --skip-pdf-ingest`` for it.

Writes data/companies/generation_summary.json with the per-run verification summary,
exit code and the last lines of output for failed runs.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGISTRY = ROOT / "data" / "companies" / "eligibility_registry.json"
SUMMARY = ROOT / "data" / "companies" / "generation_summary.json"


def _run(entry: dict) -> dict:
    ticker, period = entry["ticker"], entry["period"]
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "pipeline_mid2.py"), "--company", ticker, "--period", period],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=900,
    )
    result = {"ticker": ticker, "period": period, "tier": entry.get("tier"),
              "exit_code": proc.returncode}
    summary_path = ROOT / "data" / "companies" / ticker / period / f"{ticker}_{period}_mid2_pipeline_summary.json"
    if proc.returncode == 0 and summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        result["verification_summary"] = summary.get("verification_summary")
        result["validation_warnings"] = summary.get("validation_warnings")
    else:
        result["output_tail"] = (proc.stdout + proc.stderr).strip().splitlines()[-6:]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate all eligible company reports")
    parser.add_argument("tickers", nargs="*")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args(argv)

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    wanted = {t.upper() for t in args.tickers}
    entries = [
        e for e in registry["entries"]
        if e.get("eligible") and not e.get("legacy_reference")
        and (not wanted or e["ticker"] in wanted)
    ]
    print(f"Generating {len(entries)} company-year reports with {args.workers} workers")
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        results = list(pool.map(_run, entries))
    for r in results:
        s = r.get("verification_summary") or {}
        print(f"{r['ticker']:7} {r['period']} T{r['tier']} exit={r['exit_code']} "
              f"S={s.get('supported')} C={s.get('contradicted')} U={s.get('unverifiable')}")
    ok = sum(1 for r in results if r["exit_code"] == 0)
    SUMMARY.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "requested": len(results),
        "succeeded": ok,
        "failed": len(results) - ok,
        "results": results,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{ok}/{len(results)} succeeded -> {SUMMARY}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
