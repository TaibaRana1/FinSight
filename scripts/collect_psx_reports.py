#!/usr/bin/env python3
"""
FinSight PSX financial report collection pipeline.

Collects original annual/quarterly report PDFs for selected PSX-listed
cement and textile companies. Does NOT extract financial figures.

Usage (from FinSight repository root):
  python scripts/collect_psx_reports.py
  python scripts/collect_psx_reports.py --ticker DGKC,NML
  python scripts/collect_psx_reports.py --dry-run
  python scripts/collect_psx_reports.py --rebuild-metadata
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "psx_collection" / "company_catalog.json"
RAW_ROOT = ROOT / "data" / "raw" / "psx"
META_DIR = ROOT / "data" / "metadata"
LOG_DIR = ROOT / "logs" / "psx_collection"
STATE_PATH = META_DIR / "collection_state.json"

USER_AGENT = (
    "FinSightResearchBot/1.0 (+https://github.com/local-fyp; academic research; "
    "contact: finsight-fyp-local)"
)
REQUEST_DELAY_SEC = 1.5
CONNECT_TIMEOUT = 20
READ_TIMEOUT = 120
MAX_RETRIES = 3

STATUS_DOWNLOADED = "downloaded"
STATUS_MANUAL = "manual_download"
STATUS_NOT_FOUND = "not_found"
STATUS_RESTRICTED = "access_restricted"
STATUS_INVALID = "invalid_pdf"
STATUS_FAILED = "download_failed"
STATUS_SKIPPED_DUP = "duplicate_checksum_skipped"
STATUS_EXISTING = "already_present"

REPORT_FIELDS = [
    "report_id",
    "company_name",
    "ticker",
    "sector",
    "reporting_year",
    "reporting_period",
    "report_type",
    "publication_date",
    "original_source_url",
    "final_download_url",
    "local_relative_path",
    "download_date",
    "file_size_bytes",
    "sha256",
    "pdf_page_count",
    "status",
    "consolidated_or_standalone",
    "comparative_figures_included",
    "searchable_or_scanned",
    "complete_and_readable",
    "error_message",
]

COMPANY_FIELDS = [
    "company_name",
    "ticker",
    "sector",
    "official_website",
    "investor_relations_url",
    "psx_company_url",
    "annual_reports_available",
    "quarterly_reports_available",
    "earliest_available_year",
    "latest_available_year",
    "data_collection_status",
    "notes",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = LOG_DIR / f"collect_{stamp}.log"
    logger = logging.getLogger("psx_collect")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    logger.info("Logging to %s", log_path.relative_to(ROOT).as_posix())
    return logger


def load_catalog() -> dict[str, Any]:
    with CATALOG_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        with STATE_PATH.open(encoding="utf-8") as f:
            return json.load(f)
    return {"checksums": {}, "reports": {}}


def save_state(state: dict[str, Any]) -> None:
    META_DIR.mkdir(parents=True, exist_ok=True)
    with STATE_PATH.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "application/pdf,application/octet-stream,*/*;q=0.8",
        }
    )
    return session


def report_id(ticker: str, period: str, report_type: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_]+", "_", period)
    return f"{ticker}_{safe}_{report_type}".upper()


def local_path_for(company: dict[str, Any], report: dict[str, Any]) -> Path:
    sector = company["sector"]
    ticker = company["ticker"]
    rtype = report["report_type"]
    period = report["reporting_period"]
    folder = "annual" if rtype == "annual" else "quarterly"
    return RAW_ROOT / sector / ticker / folder / f"{period}.pdf"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def looks_like_pdf(data: bytes) -> bool:
    return data[:5] == b"%PDF-"


def inspect_pdf(path: Path) -> dict[str, Any]:
    """Return non-guessed PDF inspection fields."""
    result = {
        "pdf_page_count": "unavailable",
        "searchable_or_scanned": "unknown",
        "complete_and_readable": "unknown",
        "consolidated_or_standalone": "unknown",
        "comparative_figures_included": "unknown",
    }
    if PdfReader is None:
        result["complete_and_readable"] = "unknown_pypdf_missing"
        return result
    try:
        reader = PdfReader(str(path))
        if getattr(reader, "is_encrypted", False):
            try:
                reader.decrypt("")
            except Exception:
                result["complete_and_readable"] = "no_encrypted"
                return result
        n_pages = len(reader.pages)
        result["pdf_page_count"] = str(n_pages)
        if n_pages <= 0:
            result["complete_and_readable"] = "no_empty"
            return result
        # Sample text from early pages to classify searchable vs scanned.
        text_chars = 0
        sample_pages = min(5, n_pages)
        for i in range(sample_pages):
            try:
                text_chars += len((reader.pages[i].extract_text() or "").strip())
            except Exception:
                continue
        if text_chars >= 200:
            result["searchable_or_scanned"] = "searchable"
        elif text_chars == 0:
            result["searchable_or_scanned"] = "scanned_or_image_only"
        else:
            result["searchable_or_scanned"] = "partially_searchable"
        result["complete_and_readable"] = "yes"
        # Do not guess consolidation / comparative status without extraction.
        return result
    except Exception as exc:
        result["complete_and_readable"] = "no_unreadable"
        result["error"] = str(exc)
        return result


def classify_http_failure(status_code: int | None, exc: Exception | None) -> str:
    if status_code in (401, 403):
        return STATUS_RESTRICTED
    if status_code == 404:
        return STATUS_NOT_FOUND
    if status_code is not None and status_code >= 400:
        return STATUS_FAILED
    if exc is not None:
        return STATUS_FAILED
    return STATUS_FAILED


def download_url(
    session: requests.Session,
    url: str,
    logger: logging.Logger,
) -> tuple[bytes | None, str | None, int | None, str]:
    """
    Returns (content, final_url, status_code, status_or_ok).
    status_or_ok is 'ok' on success, else a STATUS_* code.
    """
    last_code: int | None = None
    last_exc: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info("GET %s (attempt %s/%s)", url, attempt, MAX_RETRIES)
            resp = session.get(url, timeout=(CONNECT_TIMEOUT, READ_TIMEOUT), allow_redirects=True)
            last_code = resp.status_code
            if resp.status_code == 200:
                return resp.content, str(resp.url), resp.status_code, "ok"
            if resp.status_code in (401, 403, 404):
                return None, str(resp.url), resp.status_code, classify_http_failure(resp.status_code, None)
            logger.warning("HTTP %s for %s", resp.status_code, url)
        except requests.RequestException as exc:
            last_exc = exc
            logger.warning("Request error for %s: %s", url, exc)
        time.sleep(REQUEST_DELAY_SEC * attempt)
    return None, url, last_code, classify_http_failure(last_code, last_exc)


def empty_report_row(company: dict[str, Any], report: dict[str, Any]) -> dict[str, str]:
    rid = report_id(company["ticker"], report["reporting_period"], report["report_type"])
    return {
        "report_id": rid,
        "company_name": company["company_name"],
        "ticker": company["ticker"],
        "sector": company["sector"],
        "reporting_year": str(report.get("reporting_year", "unknown")),
        "reporting_period": report["reporting_period"],
        "report_type": report["report_type"],
        "publication_date": "unavailable",
        "original_source_url": report.get("source_page_url") or "unavailable",
        "final_download_url": "unavailable",
        "local_relative_path": "unavailable",
        "download_date": "unavailable",
        "file_size_bytes": "unavailable",
        "sha256": "unavailable",
        "pdf_page_count": "unavailable",
        "status": STATUS_NOT_FOUND,
        "consolidated_or_standalone": "unknown",
        "comparative_figures_included": "unknown",
        "searchable_or_scanned": "unknown",
        "complete_and_readable": "unknown",
        "error_message": "",
    }


def ensure_company_dirs(company: dict[str, Any]) -> None:
    base = RAW_ROOT / company["sector"] / company["ticker"]
    (base / "annual").mkdir(parents=True, exist_ok=True)
    (base / "quarterly").mkdir(parents=True, exist_ok=True)
    readme = base / "README.md"
    if not readme.exists():
        readme.write_text(
            f"# {company['company_name']} ({company['ticker']})\n\n"
            f"- Sector: {company['sector']}\n"
            f"- Website: {company.get('official_website', 'unavailable')}\n"
            f"- IR / reports: {company.get('investor_relations_url', 'unavailable')}\n"
            f"- PSX: {company.get('psx_company_url', 'unavailable')}\n\n"
            "Original annual/quarterly report PDFs are stored unchanged.\n",
            encoding="utf-8",
        )


def process_report(
    session: requests.Session,
    company: dict[str, Any],
    report: dict[str, Any],
    state: dict[str, Any],
    logger: logging.Logger,
    dry_run: bool,
) -> dict[str, str]:
    row = empty_report_row(company, report)
    dest = local_path_for(company, report)
    rel = dest.relative_to(ROOT).as_posix()
    rid = row["report_id"]

    # Resume: valid existing local PDF.
    if dest.exists() and dest.stat().st_size > 0:
        digest = sha256_file(dest)
        inspection = inspect_pdf(dest)
        row.update(
            {
                "final_download_url": state.get("reports", {}).get(rid, {}).get(
                    "final_download_url", "unavailable"
                ),
                "local_relative_path": rel,
                "download_date": state.get("reports", {}).get(rid, {}).get(
                    "download_date", "unavailable"
                ),
                "file_size_bytes": str(dest.stat().st_size),
                "sha256": digest,
                "pdf_page_count": str(inspection["pdf_page_count"]),
                "status": STATUS_EXISTING
                if inspection.get("complete_and_readable") == "yes"
                else STATUS_INVALID,
                "searchable_or_scanned": inspection["searchable_or_scanned"],
                "complete_and_readable": inspection["complete_and_readable"],
                "consolidated_or_standalone": inspection["consolidated_or_standalone"],
                "comparative_figures_included": inspection["comparative_figures_included"],
            }
        )
        if inspection.get("complete_and_readable") != "yes":
            row["error_message"] = inspection.get("error", "existing_file_failed_validation")
        state["checksums"][digest] = rel
        state["reports"][rid] = dict(row)
        logger.info("Resume/existing %s -> %s", rid, rel)
        return row

    download_url_value = report.get("download_url")
    if not download_url_value:
        row["status"] = report.get("manual_status") or STATUS_MANUAL
        row["error_message"] = "no_verified_direct_download_url"
        row["original_source_url"] = report.get("source_page_url") or row["original_source_url"]
        state["reports"][rid] = dict(row)
        logger.info("Manual/not-auto %s (%s)", rid, row["status"])
        return row

    if dry_run:
        row["status"] = "dry_run_pending"
        row["final_download_url"] = download_url_value
        logger.info("DRY-RUN would download %s from %s", rid, download_url_value)
        return row

    content, final_url, http_code, status = download_url(session, download_url_value, logger)
    time.sleep(REQUEST_DELAY_SEC)

    if content is None or status != "ok":
        # Pattern-probe failures should become not_found / restricted / failed,
        # and if catalog marked optional pattern, fall back to manual when 404.
        if status == STATUS_NOT_FOUND and report.get("manual_status") == "manual_download":
            row["status"] = STATUS_MANUAL
        else:
            row["status"] = status
        row["final_download_url"] = final_url or download_url_value
        row["error_message"] = f"http_status={http_code}"
        state["reports"][rid] = dict(row)
        logger.warning("Failed %s status=%s code=%s", rid, row["status"], http_code)
        return row

    if not looks_like_pdf(content):
        # Some PSX endpoints may return HTML interstitial.
        row["status"] = STATUS_INVALID
        row["final_download_url"] = final_url or download_url_value
        row["error_message"] = "response_not_pdf_magic_header"
        # Keep a small sample for debugging outside repo? No — log only.
        logger.warning("Invalid PDF payload for %s (content-type/body not PDF)", rid)
        state["reports"][rid] = dict(row)
        return row

    digest = sha256_bytes(content)
    existing_rel = state["checksums"].get(digest)
    if existing_rel and existing_rel != rel:
        row.update(
            {
                "status": STATUS_SKIPPED_DUP,
                "final_download_url": final_url or download_url_value,
                "sha256": digest,
                "file_size_bytes": str(len(content)),
                "download_date": utc_now_iso(),
                "local_relative_path": existing_rel,
                "error_message": f"duplicate_of={existing_rel}",
            }
        )
        state["reports"][rid] = dict(row)
        logger.info("Duplicate checksum for %s matches %s", rid, existing_rel)
        return row

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".pdf.part")
    tmp.write_bytes(content)
    # Validate before finalizing.
    inspection = inspect_pdf(tmp)
    if inspection.get("complete_and_readable") not in ("yes",):
        # Still keep file if magic header OK but inspection soft-failed? Prefer quarantine.
        bad = dest.with_suffix(".invalid.pdf")
        if bad.exists():
            bad.unlink()
        tmp.replace(bad)
        row.update(
            {
                "status": STATUS_INVALID,
                "final_download_url": final_url or download_url_value,
                "local_relative_path": bad.relative_to(ROOT).as_posix(),
                "download_date": utc_now_iso(),
                "file_size_bytes": str(len(content)),
                "sha256": digest,
                "pdf_page_count": str(inspection.get("pdf_page_count", "unavailable")),
                "searchable_or_scanned": inspection.get("searchable_or_scanned", "unknown"),
                "complete_and_readable": inspection.get("complete_and_readable", "unknown"),
                "error_message": inspection.get("error", "pdf_validation_failed"),
            }
        )
        state["reports"][rid] = dict(row)
        logger.warning("Stored invalid PDF for %s at %s", rid, bad)
        return row

    if dest.exists():
        # Do not overwrite without checksum equality check.
        existing_digest = sha256_file(dest)
        if existing_digest == digest:
            tmp.unlink(missing_ok=True)
        else:
            # Keep both: leave existing, write conflict copy.
            conflict = dest.with_name(dest.stem + "_conflict_" + digest[:8] + ".pdf")
            tmp.replace(conflict)
            row.update(
                {
                    "status": STATUS_FAILED,
                    "final_download_url": final_url or download_url_value,
                    "local_relative_path": conflict.relative_to(ROOT).as_posix(),
                    "download_date": utc_now_iso(),
                    "file_size_bytes": str(len(content)),
                    "sha256": digest,
                    "error_message": "existing_file_different_checksum_not_overwritten",
                }
            )
            state["reports"][rid] = dict(row)
            logger.error("Checksum conflict for %s; left existing untouched", rid)
            return row
    else:
        tmp.replace(dest)

    row.update(
        {
            "status": STATUS_DOWNLOADED,
            "final_download_url": final_url or download_url_value,
            "local_relative_path": rel,
            "download_date": utc_now_iso(),
            "file_size_bytes": str(dest.stat().st_size),
            "sha256": digest,
            "pdf_page_count": str(inspection["pdf_page_count"]),
            "searchable_or_scanned": inspection["searchable_or_scanned"],
            "complete_and_readable": inspection["complete_and_readable"],
            "consolidated_or_standalone": inspection["consolidated_or_standalone"],
            "comparative_figures_included": inspection["comparative_figures_included"],
            "error_message": "",
        }
    )
    state["checksums"][digest] = rel
    state["reports"][rid] = dict(row)
    logger.info("Downloaded %s (%s bytes, %s pages)", rid, row["file_size_bytes"], row["pdf_page_count"])
    return row


def company_status_from_rows(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "not_started"
    statuses = {r["status"] for r in rows}
    success = {STATUS_DOWNLOADED, STATUS_EXISTING}
    if statuses <= success:
        return "complete"
    if statuses & success:
        return "partial"
    if STATUS_MANUAL in statuses and not (statuses & success):
        return "manual_required"
    if statuses & {STATUS_FAILED, STATUS_INVALID, STATUS_RESTRICTED, STATUS_NOT_FOUND}:
        return "failed_or_incomplete"
    return "in_progress"


def write_companies_csv(companies: list[dict[str, Any]], report_rows: list[dict[str, str]]) -> Path:
    META_DIR.mkdir(parents=True, exist_ok=True)
    path = META_DIR / "companies.csv"
    by_ticker: dict[str, list[dict[str, str]]] = {}
    for r in report_rows:
        by_ticker.setdefault(r["ticker"], []).append(r)

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COMPANY_FIELDS)
        writer.writeheader()
        for c in companies:
            rows = by_ticker.get(c["ticker"], [])
            # Derive earliest/latest from successful downloads when possible.
            success_years = sorted(
                int(r["reporting_year"])
                for r in rows
                if r["status"] in (STATUS_DOWNLOADED, STATUS_EXISTING)
                and str(r["reporting_year"]).isdigit()
            )
            earliest = (
                success_years[0]
                if success_years
                else c.get("earliest_available_year", "unknown")
            )
            latest = (
                success_years[-1]
                if success_years
                else c.get("latest_available_year", "unknown")
            )
            writer.writerow(
                {
                    "company_name": c["company_name"],
                    "ticker": c["ticker"],
                    "sector": c["sector"],
                    "official_website": c.get("official_website", "unavailable"),
                    "investor_relations_url": c.get("investor_relations_url", "unavailable"),
                    "psx_company_url": c.get("psx_company_url", "unavailable"),
                    "annual_reports_available": c.get("annual_reports_available", "unknown"),
                    "quarterly_reports_available": c.get("quarterly_reports_available", "unknown"),
                    "earliest_available_year": earliest,
                    "latest_available_year": latest,
                    "data_collection_status": company_status_from_rows(rows),
                    "notes": c.get("notes", ""),
                }
            )
    return path


def write_reports_csv(report_rows: list[dict[str, str]]) -> Path:
    META_DIR.mkdir(parents=True, exist_ok=True)
    path = META_DIR / "reports.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        for row in sorted(report_rows, key=lambda r: (r["sector"], r["ticker"], r["reporting_period"])):
            writer.writerow(row)
    return path


def write_collection_summary(companies: list[dict[str, Any]], report_rows: list[dict[str, str]]) -> Path:
    META_DIR.mkdir(parents=True, exist_ok=True)
    path = META_DIR / "collection_summary.md"
    success = [r for r in report_rows if r["status"] in (STATUS_DOWNLOADED, STATUS_EXISTING)]
    manual = [r for r in report_rows if r["status"] == STATUS_MANUAL]
    not_found = [r for r in report_rows if r["status"] == STATUS_NOT_FOUND]
    restricted = [r for r in report_rows if r["status"] == STATUS_RESTRICTED]
    invalid = [r for r in report_rows if r["status"] == STATUS_INVALID]
    failed = [r for r in report_rows if r["status"] == STATUS_FAILED]
    annual_success = [r for r in success if r["report_type"] == "annual"]
    quarterly_success = [r for r in success if r["report_type"] == "quarterly"]

    by_sector: dict[str, int] = {}
    for c in companies:
        by_sector[c["sector"]] = by_sector.get(c["sector"], 0) + 1

    annual_by_year: dict[str, int] = {}
    for r in annual_success:
        annual_by_year[r["reporting_year"]] = annual_by_year.get(r["reporting_year"], 0) + 1

    quarterly_by_period: dict[str, int] = {}
    for r in quarterly_success:
        quarterly_by_period[r["reporting_period"]] = quarterly_by_period.get(r["reporting_period"], 0) + 1

    lines = [
        "# PSX Report Collection Summary",
        "",
        f"- Generated (UTC): `{utc_now_iso()}`",
        f"- Catalog: `data/psx_collection/company_catalog.json`",
        "",
        "## Totals",
        "",
        f"- Total companies identified: **{len(companies)}**",
        f"- Companies by sector: " + ", ".join(f"{k}={v}" for k, v in sorted(by_sector.items())),
        f"- Total reports catalogued (incl. pending/manual): **{len(report_rows)}**",
        f"- Total reports successfully collected (downloaded or already present): **{len(success)}**",
        f"- Annual reports collected: **{len(annual_success)}**",
        f"- Quarterly reports collected: **{len(quarterly_success)}**",
        "",
        "## Annual reports by year (successful)",
        "",
    ]
    if annual_by_year:
        for year in sorted(annual_by_year):
            lines.append(f"- FY{year}: {annual_by_year[year]}")
    else:
        lines.append("- None yet")

    lines.extend(["", "## Quarterly reports by period (successful)", ""])
    if quarterly_by_period:
        for period in sorted(quarterly_by_period):
            lines.append(f"- {period}: {quarterly_by_period[period]}")
    else:
        lines.append("- None yet (quarterly URLs largely require manual IR retrieval)")

    lines.extend(
        [
            "",
            "## Status breakdown",
            "",
            f"- Successfully collected: {len(success)}",
            f"- Available for manual download: {len(manual)}",
            f"- Not found: {len(not_found)}",
            f"- Access restricted: {len(restricted)}",
            f"- Invalid / unreadable PDF: {len(invalid)}",
            f"- Download failed: {len(failed)}",
            "",
            "## Successfully collected reports",
            "",
        ]
    )
    if success:
        for r in sorted(success, key=lambda x: (x["ticker"], x["reporting_period"])):
            lines.append(
                f"- `{r['report_id']}` → `{r['local_relative_path']}` "
                f"(sha256={r['sha256'][:12]}…, pages={r['pdf_page_count']})"
            )
    else:
        lines.append("- None")

    lines.extend(["", "## Reports requiring manual download", ""])
    if manual:
        for r in sorted(manual, key=lambda x: (x["ticker"], x["reporting_period"])):
            lines.append(
                f"- `{r['report_id']}` — source: {r['original_source_url']}"
            )
    else:
        lines.append("- None")

    lines.extend(["", "## Unavailable / failed / invalid", ""])
    problems = not_found + restricted + invalid + failed
    if problems:
        for r in sorted(problems, key=lambda x: (x["status"], x["ticker"], x["reporting_period"])):
            lines.append(
                f"- `{r['report_id']}` [{r['status']}] {r.get('error_message','')} "
                f"(url={r.get('final_download_url') or r.get('original_source_url')})"
            )
    else:
        lines.append("- None recorded")

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Only original issuer/PSX PDF sources are used; unofficial summaries are not substitutes.",
            "- Missing metadata fields are recorded as `unknown` or `unavailable` (never guessed).",
            "- This summary reflects automated collection results; manual downloads should be re-run through the script after placing files into the expected paths.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def rebuild_from_disk(catalog: dict[str, Any], logger: logging.Logger) -> list[dict[str, str]]:
    """Rebuild report rows from catalog + any PDFs already on disk."""
    state = load_state()
    rows: list[dict[str, str]] = []
    for company in catalog["companies"]:
        ensure_company_dirs(company)
        for report in company.get("reports", []):
            row = empty_report_row(company, report)
            dest = local_path_for(company, report)
            rid = row["report_id"]
            if dest.exists() and dest.stat().st_size > 0:
                digest = sha256_file(dest)
                inspection = inspect_pdf(dest)
                prev = state.get("reports", {}).get(rid, {})
                row.update(
                    {
                        "final_download_url": prev.get("final_download_url", "unavailable"),
                        "local_relative_path": dest.relative_to(ROOT).as_posix(),
                        "download_date": prev.get("download_date", "unavailable"),
                        "file_size_bytes": str(dest.stat().st_size),
                        "sha256": digest,
                        "pdf_page_count": str(inspection["pdf_page_count"]),
                        "status": STATUS_EXISTING
                        if inspection.get("complete_and_readable") == "yes"
                        else STATUS_INVALID,
                        "searchable_or_scanned": inspection["searchable_or_scanned"],
                        "complete_and_readable": inspection["complete_and_readable"],
                    }
                )
                state.setdefault("checksums", {})[digest] = row["local_relative_path"]
            else:
                if not report.get("download_url"):
                    row["status"] = report.get("manual_status") or STATUS_MANUAL
                    row["error_message"] = "no_verified_direct_download_url"
                else:
                    # Keep previous state if present.
                    prev = state.get("reports", {}).get(rid)
                    if prev:
                        row = prev
                    else:
                        row["status"] = STATUS_MANUAL if report.get("manual_status") else STATUS_NOT_FOUND
                        row["final_download_url"] = report.get("download_url") or "unavailable"
            state.setdefault("reports", {})[rid] = dict(row)
            rows.append(row)
            logger.info("Indexed %s status=%s", rid, row["status"])
    save_state(state)
    return rows


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Collect PSX financial report PDFs for FinSight")
    p.add_argument("--ticker", help="Comma-separated tickers to limit collection", default="")
    p.add_argument("--dry-run", action="store_true", help="Resolve plan without downloading")
    p.add_argument(
        "--rebuild-metadata",
        action="store_true",
        help="Rebuild CSV/summary from catalog + on-disk PDFs without downloading",
    )
    p.add_argument("--delay", type=float, default=REQUEST_DELAY_SEC, help="Delay between requests")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    global REQUEST_DELAY_SEC
    REQUEST_DELAY_SEC = max(0.5, float(args.delay))

    logger = setup_logging()
    catalog = load_catalog()
    companies = catalog["companies"]
    if args.ticker:
        wanted = {t.strip().upper() for t in args.ticker.split(",") if t.strip()}
        companies = [c for c in companies if c["ticker"].upper() in wanted]
        if not companies:
            logger.error("No companies matched --ticker %s", args.ticker)
            return 2

    RAW_ROOT.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)

    if args.rebuild_metadata:
        rows = rebuild_from_disk({"companies": companies}, logger)
        write_companies_csv(companies, rows)
        write_reports_csv(rows)
        write_collection_summary(companies, rows)
        logger.info("Metadata rebuilt for %s report rows", len(rows))
        return 0

    full_catalog = load_catalog()
    all_companies = full_catalog["companies"]
    state = load_state()
    session = make_session()
    rows: list[dict[str, str]] = []

    for company in companies:
        ensure_company_dirs(company)
        logger.info("=== %s (%s) ===", company["ticker"], company["company_name"])
        for report in company.get("reports", []):
            row = process_report(session, company, report, state, logger, dry_run=args.dry_run)
            rows.append(row)
            save_state(state)

    # Always emit metadata for the full catalog, merging prior state for
    # companies not included in a partial --ticker run.
    processed_tickers = {c["ticker"] for c in companies}
    merged_rows: list[dict[str, str]] = list(rows)
    for company in all_companies:
        if company["ticker"] in processed_tickers:
            continue
        ensure_company_dirs(company)
        for report in company.get("reports", []):
            rid = report_id(company["ticker"], report["reporting_period"], report["report_type"])
            dest = local_path_for(company, report)
            if dest.exists() and dest.stat().st_size > 0:
                prev = state.get("reports", {}).get(rid)
                if prev and prev.get("status") in (STATUS_DOWNLOADED, STATUS_EXISTING):
                    merged_rows.append(prev)
                else:
                    # Re-index local PDF into state.
                    row = empty_report_row(company, report)
                    digest = sha256_file(dest)
                    inspection = inspect_pdf(dest)
                    row.update(
                        {
                            "final_download_url": (prev or {}).get("final_download_url", "unavailable"),
                            "local_relative_path": dest.relative_to(ROOT).as_posix(),
                            "download_date": (prev or {}).get("download_date", "unavailable"),
                            "file_size_bytes": str(dest.stat().st_size),
                            "sha256": digest,
                            "pdf_page_count": str(inspection["pdf_page_count"]),
                            "status": STATUS_EXISTING
                            if inspection.get("complete_and_readable") == "yes"
                            else STATUS_INVALID,
                            "searchable_or_scanned": inspection["searchable_or_scanned"],
                            "complete_and_readable": inspection["complete_and_readable"],
                        }
                    )
                    state.setdefault("checksums", {})[digest] = row["local_relative_path"]
                    state.setdefault("reports", {})[rid] = dict(row)
                    merged_rows.append(row)
            else:
                prev = state.get("reports", {}).get(rid)
                if prev:
                    merged_rows.append(prev)
                else:
                    row = empty_report_row(company, report)
                    if not report.get("download_url"):
                        row["status"] = report.get("manual_status") or STATUS_MANUAL
                        row["error_message"] = "no_verified_direct_download_url"
                    state.setdefault("reports", {})[rid] = dict(row)
                    merged_rows.append(row)
    save_state(state)

    write_companies_csv(all_companies, merged_rows)
    write_reports_csv(merged_rows)
    summary = write_collection_summary(all_companies, merged_rows)
    logger.info("Wrote metadata to %s", META_DIR.relative_to(ROOT).as_posix())
    logger.info("Summary: %s", summary.relative_to(ROOT).as_posix())

    n_ok = sum(1 for r in merged_rows if r["status"] in (STATUS_DOWNLOADED, STATUS_EXISTING))
    logger.info("Done. Successful PDFs: %s / %s catalogued rows", n_ok, len(merged_rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
