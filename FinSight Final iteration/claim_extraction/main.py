"""Run FinSight claim extraction for the SYS FY2025 generated report."""
from __future__ import annotations

import json
import sys

from extract import run_extract


def main() -> int:
    print("=== FinSight Claim Extraction ===")
    document = run_extract()

    print(f"source : {document['source_report']}")
    print(f"method : {document['extraction_method']}")
    print(f"claims : {document['claim_count']}")
    print(f"output : {document['_output_path']}")
    print()

    for claim in document["claims"]:
        print(
            f"{claim['claim_id']}: {claim['metric']} | "
            f"value={claim['claimed_value']} {claim['unit']} | "
            f"period={claim['period']} | "
            f"compare={claim.get('comparison_period')} | "
            f"evidence={claim['evidence_id']}"
        )

    # Also print first claim as JSON sample
    if document["claims"]:
        print("\nSample claim JSON:")
        print(json.dumps(document["claims"][0], indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())
