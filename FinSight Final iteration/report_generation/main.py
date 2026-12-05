"""Run FinSight Mid-2 report generation for Systems Limited."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from writer import llm_available, run_writer  # noqa: E402


def main() -> int:
    print("=== FinSight Report Generation (Mid-2 multi-agent) ===")
    print(f"LLM available: {llm_available()}")
    print("If LLM unavailable, deterministic multi-agent writer is used (explicitly labeled).")

    bundle = run_writer(use_llm=True)
    print("\n----- GENERATED REPORT (first 2500 chars) -----\n")
    print(bundle["report_text"][:2500])
    print("\n----- END PREVIEW -----\n")
    print(f"mode: {bundle['generation_mode']}")
    print(f"note: {bundle.get('mode_note')}")
    print(f"TXT : {bundle['_txt_path']}")
    print(f"JSON: {bundle['_json_path']}")
    print(f"evidence_ids: {len(bundle['evidence_ids'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
