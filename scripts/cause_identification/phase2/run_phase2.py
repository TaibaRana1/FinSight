"""CLI: run Cause Identification Phase 2 anomaly detection."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase2.anomaly_detection_service import detect_anomalies  # noqa: E402
from cause_identification.phase2.anomaly_output_repository import (  # noqa: E402
    write_phase2_outputs,
)
from cause_identification.phase2.paths import PHASE2_DERIVED  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cause Identification Phase 2 runner")
    parser.add_argument("--output-dir", type=Path, default=PHASE2_DERIVED)
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args(argv)

    payload = detect_anomalies(verify_freeze=True)
    if not args.no_write:
        out = write_phase2_outputs(payload, output_dir=args.output_dir)
        print(f"Wrote Phase 2 outputs to: {out}")
    print(json.dumps(payload["classification_counts"], indent=2))
    print(f"records_assessed={payload['records_assessed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
