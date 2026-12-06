#!/usr/bin/env python3
"""
FinSight PSX financial statement extraction.

Modes:
  python scripts/extract_psx_financials.py              # pilot (DGKC/NML/FML) → data/processed/*.csv
  python scripts/extract_psx_financials.py --all        # all collected PDFs → data/processed/*_all.csv
  python scripts/extract_psx_financials.py --ticker KOHC
  python scripts/extract_psx_financials.py --all --dry-run-pages

Pilot outputs are never overwritten by --all (writes *_all files only).
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from psx_extraction.page_finder import find_statement_pages  # noqa: E402
from psx_extraction.statement_extractor import (  # noqa: E402
    extract_report,
    observations_to_dicts,
)
from psx_extraction.validate import validate_observations  # noqa: E402

PILOT_TICKERS = ("DGKC", "NML", "FML")
REPORTS_CSV = ROOT / "data" / "metadata" / "reports.csv"
OUT_DIR = ROOT / "data" / "processed"

OBS_FIELDS = [
    "extraction_id",
    "report_id",
    "company_name",
    "ticker",
    "sector",
    "reporting_year",
    "reporting_period",
    "report_frequency",
    "fiscal_year_end_date",
    "statement_basis",
    "statement_type",
    "original_item_label",
    "standardized_item_name",
    "original_value_text",
    "original_value_numeric",
    "normalized_value",
    "value_sign_convention",
    "currency",
    "unit",
    "unit_scale_factor",
    "comparative_period_label",
    "is_restated_comparative",
    "is_missing",
    "is_zero",
    "source_pdf_filename",
    "source_pdf_relative_path",
    "source_pdf_page_number",
    "printed_page_label",
    "extraction_method",
    "extraction_confidence",
    "validation_status",
    "notes",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def load_collected_reports(
    tickers: list[str] | None = None,
    pilot_only: bool = False,
) -> list[dict]:
    """Load extractable annual reports from reports.csv (local PDF present)."""
    rows: list[dict] = []
    with REPORTS_CSV.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("report_type") not in {"annual", ""} and r.get("report_type") != "annual":
                # reports.csv uses report_type=annual
                pass
            if r.get("report_type") and r["report_type"] != "annual":
                continue
            rel = (r.get("local_relative_path") or "").strip()
            if not rel or rel == "unavailable":
                continue
            path = ROOT / rel
            if not path.exists():
                continue
            ticker = r["ticker"].strip().upper()
            if pilot_only and ticker not in PILOT_TICKERS:
                continue
            if tickers and ticker not in tickers:
                continue
            year = int(r["reporting_year"])
            rows.append(
                {
                    "report_id": r["report_id"],
                    "company_name": r["company_name"],
                    "ticker": ticker,
                    "sector": r["sector"],
                    "reporting_year": year,
                    "reporting_period": r.get("reporting_period") or f"FY{year}",
                    "fiscal_year_end_date": f"{year}-06-30",
                    "source_pdf_filename": path.name,
                    "source_pdf_relative_path": rel.replace("\\", "/"),
                }
            )
    rows.sort(key=lambda x: (x["sector"], x["ticker"], x["reporting_year"]))
    return rows


def dedupe_observations(rows: list[dict]) -> list[dict]:
    """Keep highest-confidence row per extraction_id."""
    best: dict[str, dict] = {}
    for r in rows:
        eid = r["extraction_id"]
        prev = best.get(eid)
        if prev is None or float(r.get("extraction_confidence") or 0) > float(
            prev.get("extraction_confidence") or 0
        ):
            best[eid] = r
    return list(best.values())


def write_summary(
    observations: list[dict],
    logs: list[dict],
    issues: list,
    page_rows: list[dict],
    processed: list[str],
    missing_pdfs: list[str],
    summary_path: Path,
    mode_label: str,
) -> None:
    cur = [o for o in observations if o.get("comparative_period_label") in {"unavailable", "", None}]
    cmp_n = len(observations) - len(cur)
    by_co = Counter(o["ticker"] for o in cur)
    by_year = Counter(o["reporting_period"] for o in cur)
    by_stmt = Counter(o["statement_type"] for o in cur)
    by_basis = Counter(o["statement_basis"] for o in cur)
    by_item = Counter(o["standardized_item_name"] for o in cur)
    by_method = Counter(o["extraction_method"] for o in cur)
    confs = [float(o["extraction_confidence"]) for o in cur]
    status = Counter(o["validation_status"] for o in observations)
    conf_dist = Counter(str(round(c, 2)) for c in confs)

    missing_priority = [i for i in issues if i.check_name == "missing_priority_item"]
    failures = [i for i in issues if i.severity == "error"]
    warns = [i for i in issues if i.severity == "warn"]
    infos = [i for i in issues if i.severity == "info"]

    miss_item = Counter()
    for i in missing_priority:
        # detail like "profit_or_loss:operating_profit not extracted"
        detail = i.detail
        if ":" in detail:
            miss_item[detail.split(":", 1)[1].split(" ", 1)[0]] += 1
        else:
            miss_item[detail] += 1

    empty = [l for l in logs if l.get("status") == "empty_extraction"]
    needs_manual = [l for l in logs if l.get("status") in {"needs_manual_or_ocr", "failed"}]

    lines = [
        f"# PSX Financial Extraction Summary ({mode_label})",
        "",
        f"- Generated (UTC): `{utc_now()}`",
        f"- PDFs processed: **{len(processed)}**",
        f"- PDFs missing on disk (requested but absent): **{len(missing_pdfs)}**",
        f"- Total observations (incl. comparative): **{len(observations)}**",
        f"- Current-period observations: **{len(cur)}**",
        f"- Comparative-period observations: **{cmp_n}**",
        "",
        "## Company coverage (current-period rows)",
        "",
    ]
    for t, n in sorted(by_co.items()):
        lines.append(f"- {t}: {n}")
    lines.extend(["", "## Financial-year coverage", ""])
    for p, n in sorted(by_year.items()):
        lines.append(f"- {p}: {n}")
    lines.extend(["", "## Coverage by statement type", ""])
    for s, n in sorted(by_stmt.items()):
        lines.append(f"- {s}: {n}")
    lines.extend(["", "## Coverage by statement basis", ""])
    for s, n in sorted(by_basis.items()):
        lines.append(f"- {s}: {n}")
    lines.extend(["", "## Coverage by standardized item (current-period)", ""])
    for s, n in sorted(by_item.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"- {s}: {n}")
    lines.extend(["", "## Extraction methods", ""])
    for m, n in sorted(by_method.items()):
        lines.append(f"- {m}: {n}")
    lines.extend(
        [
            "",
            "## Confidence (current-period)",
            "",
            f"- min={min(confs) if confs else 'n/a'} "
            f"median≈{sorted(confs)[len(confs)//2] if confs else 'n/a'} "
            f"max={max(confs) if confs else 'n/a'}",
            "",
            "## Confidence distribution",
            "",
        ]
    )
    for k, n in sorted(conf_dist.items(), key=lambda x: -float(x[0])):
        lines.append(f"- {k}: {n}")
    lines.extend(["", "## Validation status counts", ""])
    for k, n in sorted(status.items()):
        lines.append(f"- {k}: {n}")
    lines.extend(
        [
            "",
            f"## Validation issues: {len(issues)} "
            f"(errors={len(failures)}, warnings={len(warns)}, info={len(infos)}; "
            f"missing_priority={len(missing_priority)})",
            "",
            "### Missing-priority item frequency",
            "",
        ]
    )
    for k, n in sorted(miss_item.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"- {k}: {n}")
    if failures:
        lines.extend(["", "### Errors (flagged, not auto-corrected)", ""])
        for i in failures[:40]:
            lines.append(
                f"- ERROR `{i.check_name}` {i.ticker} {i.reporting_period} "
                f"{i.statement_basis}: {i.detail}"
            )
    lines.extend(
        [
            "",
            "## Empty extractions / manual-OCR flags",
            "",
            f"- empty_extraction log rows: {len(empty)}",
            f"- needs_manual_or_ocr / failed log rows: {len(needs_manual)}",
            "",
        ]
    )
    for l in (empty + needs_manual)[:30]:
        lines.append(
            f"- `{l.get('report_id')}` {l.get('event')}: {l.get('detail')} [{l.get('status')}]"
        )

    lines.extend(["", "## Example current-period observations", ""])
    examples = [
        o
        for o in cur
        if o["standardized_item_name"]
        in {"revenue", "gross_profit", "total_assets", "operating_cash_flow", "equity"}
    ][:20]
    for o in examples:
        lines.append(
            f"- `{o['extraction_id']}` label=`{o['original_item_label']}` "
            f"value={o['original_value_text']} unit={o['unit']} "
            f"page={o['source_pdf_page_number']} file=`{o['source_pdf_relative_path']}`"
        )

    lines.extend(
        [
            "",
            "## Outputs",
            "",
            f"- `{summary_path.name}` and sibling `*_all` / pilot CSVs under `data/processed/`",
            "",
            "## Schema / layout notes",
            "",
            "- Columns follow `data/metadata/extraction_schema_proposal.md`.",
            "- Comparative columns are separate rows.",
            "- `operating_expenses` only when labeled or as unlabeled total under an "
            "`Operating expenses` heading (not derived from admin+distribution).",
            "- `total_liabilities` only when explicitly labeled (not inferred from "
            "equity + liabilities identity).",
            "- Garbled embedded-font PL labels (e.g. ILP) may use "
            "`garbled_label_order_inferred` notes; original printed glyphs kept in notes.",
            "- KOHC faces use absolute `Rupees` (unit=`absolute`, scale=1).",
            "- FML dual-column faces use `dual_column_text`.",
            "- Pilot archive: `data/processed/pilot/`.",
            "",
        ]
    )
    summary_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticker", default="", help="Comma-separated tickers")
    parser.add_argument(
        "--all",
        action="store_true",
        help="Extract all collected annual PDFs from reports.csv into *_all outputs",
    )
    parser.add_argument("--dry-run-pages", action="store_true")
    args = parser.parse_args()

    tickers = [t.strip().upper() for t in args.ticker.split(",") if t.strip()] or None
    pilot_only = not args.all and tickers is None
    if tickers and not args.all:
        # ticker filter on collected set (may include non-pilot)
        pilot_only = False

    reports = load_collected_reports(tickers=tickers, pilot_only=pilot_only)
    if not reports:
        print("No collected PDFs matched filters.")
        return 1

    if args.all:
        obs_path = OUT_DIR / "financial_observations_all.csv"
        log_path = OUT_DIR / "extraction_log_all.csv"
        val_path = OUT_DIR / "validation_report_all.csv"
        page_path = OUT_DIR / "statement_page_index_all.csv"
        summary_path = OUT_DIR / "extraction_summary_all.md"
        mode_label = "All collected PDFs"
    else:
        obs_path = OUT_DIR / "financial_observations.csv"
        log_path = OUT_DIR / "extraction_log.csv"
        val_path = OUT_DIR / "validation_report.csv"
        page_path = OUT_DIR / "statement_page_index.csv"
        summary_path = OUT_DIR / "extraction_summary.md"
        mode_label = "Pilot"

    if args.dry_run_pages:
        for meta in reports:
            path = ROOT / meta["source_pdf_relative_path"]
            print(path, "exists=" + str(path.exists()))
            if path.exists():
                for h in find_statement_pages(str(path)):
                    print(
                        f"  p{h.pdf_page_number} {h.statement_basis}/{h.statement_type} "
                        f"dual={h.dual_column} title={h.title_as_printed!r}"
                    )
        return 0

    all_obs: list[dict] = []
    all_logs: list[dict] = []
    all_pages: list[dict] = []
    processed: list[str] = []
    missing_pdfs: list[str] = []

    for meta in reports:
        path = ROOT / meta["source_pdf_relative_path"]
        if not path.exists():
            missing_pdfs.append(meta["source_pdf_relative_path"])
            all_logs.append(
                {
                    "report_id": meta["report_id"],
                    "ticker": meta["ticker"],
                    "reporting_period": meta["reporting_period"],
                    "event": "missing_pdf",
                    "detail": meta["source_pdf_relative_path"],
                    "status": "failed",
                }
            )
            continue
        print(f"Extracting {meta['report_id']} ...")
        obs, pages, logs = extract_report(str(path), meta)
        all_obs.extend(observations_to_dicts(obs))
        all_pages.extend(pages)
        all_logs.extend(logs)
        processed.append(meta["report_id"])
        print(f"  observations={len(obs)} pages_indexed={len(pages)}")

    all_obs = dedupe_observations(all_obs)
    updated, issues = validate_observations(all_obs)
    issue_rows = [
        {
            "report_id": i.report_id,
            "ticker": i.ticker,
            "reporting_period": i.reporting_period,
            "statement_basis": i.statement_basis,
            "check_name": i.check_name,
            "severity": i.severity,
            "detail": i.detail,
            "related_extraction_ids": i.related_extraction_ids,
        }
        for i in issues
    ]

    write_csv(obs_path, updated, OBS_FIELDS)
    write_csv(log_path, all_logs)
    write_csv(val_path, issue_rows)
    write_csv(page_path, all_pages)
    write_summary(
        updated, all_logs, issues, all_pages, processed, missing_pdfs, summary_path, mode_label
    )

    print(f"Wrote {obs_path}")
    print(f"Wrote {log_path}")
    print(f"Wrote {val_path}")
    print(f"Wrote {page_path}")
    print(f"Wrote {summary_path}")
    print(
        f"Done. processed={len(processed)} observations={len(updated)} "
        f"validation_issues={len(issue_rows)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
