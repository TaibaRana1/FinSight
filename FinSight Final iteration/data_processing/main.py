"""Run FinSight Iteration 2 data-processing pipeline for Systems Limited."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from clean import run_clean
from metrics import run_metrics
from validate import run_validate


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    print("=== FinSight Iteration 2: Data Processing ===")
    print(f"Project root: {root}")

    print("\n[1/3] Cleaning...")
    cleaned = run_clean()
    print(f"  -> {cleaned['_output_path']}")
    print(f"  records={len(cleaned['records'])} flags={len(cleaned['cleaning_flags'])}")

    print("\n[2/3] Validating...")
    report = run_validate()
    print(f"  -> {report['_output_path']}")
    print(f"  passed={report['passed']} errors={report['error_count']} warnings={report['warning_count']}")
    for err in report["errors"]:
        print(f"  ERROR [{err['code']}] {err['message']}")
    if not report["passed"]:
        print("Validation failed — metrics step skipped.")
        return 1

    print("\n[3/3] Calculating metrics...")
    metrics = run_metrics()
    print(f"  -> {metrics['_output_path']}")
    print("  Headline FY2025:")
    for name, value in metrics["headline_fy2025"].items():
        print(f"    {name}: {value}")

    print("\nBenchmark check:")
    for row in metrics["benchmarks"]["results"]:
        status = "OK" if row["match"] else "MISMATCH"
        print(
            f"  [{status}] {row['period']} {row['metric']}: "
            f"got {row['got']} expected {row['expected']}"
        )

    summary = {
        "clean": cleaned["_output_path"],
        "validation": report["_output_path"],
        "metrics": metrics["_output_path"],
        "validation_passed": report["passed"],
        "benchmarks_all_match": metrics["benchmarks"]["all_match"],
        "headline_fy2025": metrics["headline_fy2025"],
    }
    summary_path = root / "data" / "metrics" / "SYS_pipeline_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\nSummary -> {summary_path}")
    return 0 if metrics["benchmarks"]["all_match"] else 2


if __name__ == "__main__":
    sys.exit(main())
