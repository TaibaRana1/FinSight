"""Root entrypoint — delegates to FinSight Final iteration report_generation."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

FINAL_MAIN = (
    Path(__file__).resolve().parents[1]
    / "FinSight Final iteration"
    / "report_generation"
    / "main.py"
)


def main() -> int:
    if not FINAL_MAIN.exists():
        print(f"Missing Mid-2 report_generation main: {FINAL_MAIN}", file=sys.stderr)
        return 1
    runpy.run_path(str(FINAL_MAIN), run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
