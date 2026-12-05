"""Run Mid-2 multi-source ingestion + independent reference store build."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as a script from this folder
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data_ingestion.multi_source import (  # noqa: E402
    load_all_sources,
    merge_draft_with_curated,
)
from data_ingestion.pdf_statements import save_json  # noqa: E402
from data_ingestion.reference_store import build_independent_reference  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FinSight Mid-2 data ingestion")
    parser.add_argument("--entity", default="SYS")
    parser.add_argument("--name", default="Systems Limited")
    parser.add_argument(
        "--pdf-limit",
        type=int,
        default=None,
        help="Optional cap on PDFs processed (useful for quick tests)",
    )
    parser.add_argument(
        "--skip-pdfs",
        action="store_true",
        help="Only load auxiliary sources + build reference store",
    )
    args = parser.parse_args(argv)

    print("=== FinSight Mid-2: Data Ingestion ===")
    bundle = load_all_sources(
        entity=args.entity,
        entity_name=args.name,
        ingest_pdfs=not args.skip_pdfs,
        pdf_limit=args.pdf_limit,
        save=True,
    )
    print(f"statements/PDF extracts: {len(bundle.statements)}")
    print(f"quarterly/other PDFs:    {len(bundle.quarterly)}")
    print(f"news items:              {len(bundle.news)}")
    print(f"market files:            {len(bundle.market)}")
    print(f"industry files:          {len(bundle.industry)}")

    curated_path = ROOT / "data" / "raw" / "SYS" / "SYS_annual.json"
    if curated_path.exists() and bundle.draft_raw is not None:
        curated = json.loads(curated_path.read_text(encoding="utf-8"))
        merged = merge_draft_with_curated(curated, bundle.draft_raw)
        out = ROOT / "data" / "ingestion" / f"{args.entity}_curated_with_pdf_review.json"
        save_json(merged, out)
        print(f"curated+pdf review -> {out}")

    print("\nBuilding independent reference store...")
    ref = build_independent_reference()
    print(f"reference -> {ref['_output_path']}")
    print(
        "independence:",
        ref["independence_summary"]["fields_from_ar2024_original"],
        "AR2024-original fields;",
        "cross-source diffs:",
        len(ref["cross_source_differences_vs_generation"]),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
