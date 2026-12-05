"""Compatibility shim: root report_generation delegates to FinSight Final iteration.

Fixes the broken path that previously looked for data/clean under the repo root.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINAL_RG = ROOT / "FinSight Final iteration" / "report_generation"

if str(FINAL_RG) not in sys.path:
    sys.path.insert(0, str(FINAL_RG))

from writer import (  # noqa: E402
    build_claim_ledger,
    default_clean_path,
    default_metrics_path,
    default_report_json_path,
    default_report_txt_path,
    generate_report_bundle,
    llm_available,
    load_json,
    project_root,
    run_writer,
    save_report_bundle,
)

__all__ = [
    "build_claim_ledger",
    "default_clean_path",
    "default_metrics_path",
    "default_report_json_path",
    "default_report_txt_path",
    "generate_report_bundle",
    "llm_available",
    "load_json",
    "project_root",
    "run_writer",
    "save_report_bundle",
]


if __name__ == "__main__":
    result = run_writer()
    print(result["report_text"][:1500])
    print(f"TXT -> {result['_txt_path']}")
    print(f"mode={result['generation_mode']}")
