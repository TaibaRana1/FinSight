"""CLI for external financial-report auditing."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline import audit_report_file, project_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit an external financial report PDF")
    parser.add_argument("pdf", type=str, help="Path to external report PDF")
    parser.add_argument("--entity", type=str, default=None, help="Optional entity hint, e.g. SYS")
    parser.add_argument("--period", type=str, default=None, help="Optional period hint, e.g. FY2025")
    parser.add_argument("--max-pages", type=int, default=40)
    args = parser.parse_args(argv)

    path = Path(args.pdf)
    if not path.is_absolute():
        # allow paths relative to Final iteration root or CWD
        cand = project_root() / path
        path = cand if cand.exists() else Path(args.pdf)

    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 1

    result = audit_report_file(
        path,
        entity_hint=args.entity,
        period_hint=args.period,
        max_pages=args.max_pages,
        save=True,
    )
    print(json.dumps(
        {
            "ok": result.get("ok"),
            "source_name": result.get("source_name"),
            "entity": result.get("entity"),
            "primary_period": result.get("primary_period"),
            "claim_count": len(result.get("claims") or []),
            "summary": (result.get("verification") or {}).get("summary"),
            "trust_score": result.get("trust_score"),
            "output_path": result.get("output_path"),
            "error": result.get("error"),
        },
        indent=2,
    ))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
