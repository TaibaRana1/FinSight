"""CLI: run Cause Identification Phase 3 contribution analysis."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase3.contribution_analysis_service import (  # noqa: E402
    run_contribution_analysis,
)
from cause_identification.phase3.contribution_output_repository import (  # noqa: E402
    write_phase3_outputs,
)
from cause_identification.phase3.paths import PHASE3_DERIVED  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cause Identification Phase 3 runner")
    parser.add_argument("--output-dir", type=Path, default=PHASE3_DERIVED)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)

    payload = run_contribution_analysis(verify_freeze=True)
    if not args.no_write:
        out = write_phase3_outputs(payload, output_dir=args.output_dir)
        print(f"Wrote Phase 3 outputs to: {out}")
    print(json.dumps(payload["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
