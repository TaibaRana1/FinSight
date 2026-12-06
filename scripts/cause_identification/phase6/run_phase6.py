"""CLI: Cause Identification Phase 6 — Financial Impact Interpretation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase6.impact_interpretation_service import (  # noqa: E402
    run_phase6_interpretation,
)
from cause_identification.phase6.impact_output_repository import (  # noqa: E402
    write_phase6_outputs,
)
from cause_identification.phase6.paths import PHASE6_DERIVED  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cause Identification Phase 6 — Financial Impact Interpretation"
    )
    parser.add_argument("--output-dir", type=Path, default=PHASE6_DERIVED)
    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--skip-freeze-verify", action="store_true")
    args = parser.parse_args(argv)

    payload = run_phase6_interpretation(verify_freeze=not args.skip_freeze_verify)
    if not args.no_write:
        out = write_phase6_outputs(payload, output_dir=args.output_dir)
        print(f"Wrote Cause Identification Phase 6 outputs to: {out}")
    print(json.dumps(payload["summary"], indent=2))
    if not payload["summary"].get("validation_pass"):
        print("WARNING: one or more validation checks FAILED", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
