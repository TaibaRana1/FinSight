"""CLI: Cause Identification Phase 4 cross-statement relationship analysis."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase4.cross_statement_analysis_service import (  # noqa: E402
    run_phase4_analysis,
)
from cause_identification.phase4.paths import PHASE4_DERIVED  # noqa: E402
from cause_identification.phase4.relationship_output_repository import (  # noqa: E402
    write_phase4_outputs,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cause Identification Phase 4 runner")
    parser.add_argument("--output-dir", type=Path, default=PHASE4_DERIVED)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)
    payload = run_phase4_analysis(verify_freeze=True)
    if not args.no_write:
        out = write_phase4_outputs(payload, output_dir=args.output_dir)
        print(f"Wrote Cause Identification Phase 4 outputs to: {out}")
    print(json.dumps(payload["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
