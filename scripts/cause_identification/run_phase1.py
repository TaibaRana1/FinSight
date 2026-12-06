"""CLI: run Cause Identification Phase 1 pipeline and write derived outputs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.engine import run_phase1_pipeline  # noqa: E402
from cause_identification.paths import DERIVED_ROOT  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cause Identification Phase 1 runner")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DERIVED_ROOT,
        help="Directory for derived JSON/CSV outputs (never Stage B path)",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Compute only; do not write files",
    )
    args = parser.parse_args(argv)
    result = run_phase1_pipeline(
        write_outputs=not args.no_write,
        output_dir=args.output_dir,
    )
    summary = result["summary"]
    print(json.dumps(summary, indent=2))
    print(f"Stage B rows validated: {result['stage_b_validation']['row_count']}")
    if not args.no_write:
        print(f"Wrote outputs to: {result.get('output_dir')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
