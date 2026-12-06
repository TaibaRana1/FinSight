"""CLI: Cause Identification Phase 5 explanation assembly."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase5.explanation_assembly_service import (  # noqa: E402
    run_phase5_assembly,
)
from cause_identification.phase5.explanation_output_repository import (  # noqa: E402
    write_phase5_outputs,
)
from cause_identification.phase5.paths import PHASE5_DERIVED  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cause Identification Phase 5 runner")
    parser.add_argument("--output-dir", type=Path, default=PHASE5_DERIVED)
    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--skip-freeze-verify", action="store_true")
    args = parser.parse_args(argv)

    payload = run_phase5_assembly(verify_freeze=not args.skip_freeze_verify)
    if not args.no_write:
        out = write_phase5_outputs(payload, output_dir=args.output_dir)
        print(f"Wrote Cause Identification Phase 5 outputs to: {out}")
    print(json.dumps(payload["summary"], indent=2))
    if not payload["summary"].get("validation_pass"):
        print("WARNING: one or more validation checks FAILED", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
