"""CLI: create Phase 7 coverage snapshot + Phase 6 freeze (read-only over 1–6)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[2]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.phase7.freeze_verification import verify_prior_phases  # noqa: E402
from cause_identification.phase7.paths import PHASE7_DERIVED  # noqa: E402
from cause_identification.phase7.presentation_data_service import get_service  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cause Identification Phase 7 snapshot")
    parser.add_argument("--output-dir", type=Path, default=PHASE7_DERIVED)
    args = parser.parse_args(argv)

    freeze = verify_prior_phases()
    svc = get_service()
    coverage = svc.coverage()
    health = svc.health()
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()
    summary = {
        "generated_at_utc": generated,
        "phase": "cause_identification_phase7",
        "health": health,
        "companies_count": len(coverage["companies"]),
        "periods": coverage["periods"],
        "anomaly_count": sum(c["anomaly_count"] for c in coverage["companies"]),
        "ui_routes": ["/causes", "/causes/explorer", "/causes/coverage", "/causes/limitations"],
        "api_prefix": "/api/causes",
        "freeze_ok": True,
        "phase6_freeze_created_or_verified": bool(freeze.get("phase6_freeze")),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out / "coverage_report.json").write_text(
        json.dumps({"generated_at_utc": generated, **coverage}, indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
