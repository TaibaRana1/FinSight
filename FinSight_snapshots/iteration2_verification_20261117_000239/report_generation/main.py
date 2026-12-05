"""Run FinSight report generation for Systems Limited (SYS)."""
from __future__ import annotations

import sys

from writer import llm_available, run_writer


def main() -> int:
    print("=== FinSight Report Generation ===")
    print(f"LLM available: {llm_available()} (template fallback used if False)")

    bundle = run_writer(use_llm=True)

    print("\n----- GENERATED REPORT -----\n")
    print(bundle["report_text"])
    print("----- END REPORT -----\n")
    print(f"mode: {bundle['generation_mode']}")
    print(f"TXT : {bundle['_txt_path']}")
    print(f"JSON: {bundle['_json_path']}")
    print(f"evidence_ids: {len(bundle['evidence_ids'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
