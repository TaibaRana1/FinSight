"""Verification against a genuinely separate, externally published source.

Every other verification layer in FinSight reads the issuer's own annual-report PDF, or data
extracted from it (Stage B, the curated reference, the PDF re-read, the prior-year filing).
Agreement between those layers shows the pipeline copies the annual report consistently; it
cannot show that the extracted figure is what an independent publisher reports.

This module compares report figures with the **PSX Data Portal** company page
(``https://dps.psx.com.pk/company/<TICKER>``, "Financials" section, data supplied to PSX by
Capital Stake). It is published by the exchange, not by FinSight, and was not derived from
FinSight's extraction. Limits of this source, kept visible in every result:

* It publishes three annual metrics only: Sales, Profit after Taxation and EPS (last 4 years).
* Amounts are in thousands of rupees ("All numbers in thousands (000's) except EPS"). The
  currency of the table is not stated; the page quotes prices in "Rs.", so PKR is inferred.
* Its basis (consolidated or standalone) is not stated, and Capital Stake warns that figures
  "might have been standardized". A figure is therefore only marked **Verified** when the
  values agree within the source's rounding; a difference that matches the annual report's
  *other* basis is reported as Insufficient Evidence, never as Verified or Mismatch.
* Its column headers are years. Year ``Y`` is aligned with dataset period ``FY{Y}`` (the
  financial year ending in ``Y``); a value that only agrees with a neighbouring year is
  reported as Period Mismatch.

The comparison never runs against the network: live pages are fetched only by the snapshot
command (``python external_sources.py fetch NML ...``), which stores the page's Financials
section, its SHA-256 and the retrieval time under ``data/independent_sources/psx_dps/``.
Report generation and tests read only those snapshots (or fixtures). Nothing here changes an
original financial value: results sit beside the figures, in their own layer.
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

FFI_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_DIR = FFI_ROOT / "data" / "independent_sources" / "psx_dps"
SCHEMA_VERSION = 1
METHOD = "external_source_v1"

SOURCE_ID = "psx_dps"
SOURCE_NAME = "PSX Data Portal - company financials"
SOURCE_PUBLISHER = "Pakistan Stock Exchange (data powered by Capital Stake)"
URL_TEMPLATE = "https://dps.psx.com.pk/company/{ticker}"

VERIFIED = "Verified"
MISMATCH = "Mismatch"
UNAVAILABLE = "Unavailable"
PERIOD_MISMATCH = "Period Mismatch"
INSUFFICIENT = "Insufficient Evidence"
STATUSES = (VERIFIED, MISMATCH, UNAVAILABLE, PERIOD_MISMATCH, INSUFFICIENT)

# Source row label -> FinSight canonical metric. EPS has no FinSight figure to compare with.
SOURCE_METRICS = {"Sales": "Revenue", "Profit after Taxation": "NetIncome", "EPS": "EPS"}
# FinSight canonical metric -> Stage B standardized metric (for other-basis / restated figures)
STAGE_B_METRICS = {"Revenue": "revenue", "NetIncome": "profit_after_tax"}
REPORT_METRICS = ("Revenue", "NetIncome")
SCALE_WORDS = {"thousands": 1_000.0, "millions": 1_000_000.0, "billions": 1_000_000_000.0}
# A value agrees when it differs by no more than one unit of the coarser source precision
# (the source rounds to whole thousands): a pure rounding allowance, nothing wider.
DEFAULT_ABS_TOLERANCE_UNITS = 1.0

CONSOLIDATED = {"consolidated"}
STANDALONE = {"separate", "unconsolidated", "standalone"}


class SnapshotError(ValueError):
    """A snapshot is missing, unreadable, tampered with, or not a PSX Financials section."""


# --------------------------------------------------------------------------- parsing
class _TableParser(HTMLParser):
    """Collect the tables inside the Financials section, keyed by tab panel name."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.panel: str | None = None
        self.tables: dict[str, list[list[str]]] = {}
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "div" and "tabs__panel" in (a.get("class") or "").split():
            self.panel = a.get("data-name")
            self.tables.setdefault(self.panel or "", [])
        elif tag == "tr" and self.panel is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self.panel is not None and any(self._row):
                self.tables[self.panel].append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def _number(text: str) -> float | None:
    t = (text or "").strip().replace(",", "")
    if not t or t in {"-", "--", "N/A", "n/a"}:
        return None
    negative = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    try:
        value = float(t)
    except ValueError:
        return None
    return -value if negative else value


def extract_financials_section(page_html: str) -> str:
    """The Financials section of a PSX company page, up to and including the data credit."""
    start = page_html.find('id="financials"')
    if start < 0:
        raise SnapshotError("page has no Financials section (id=\"financials\")")
    start = page_html.rfind("<div", 0, start)
    end_marker = page_html.find('id="ratios"', start)
    end = page_html.rfind("<div", start, end_marker) if end_marker > 0 else len(page_html)
    return page_html[start:end]


def parse_financials_section(section_html: str) -> dict[str, Any]:
    """Parse the Annual and Quarterly tables plus the unit statement and data disclaimer."""
    text = html_lib.unescape(re.sub(r"<[^>]+>", " ", section_html))
    text = " ".join(text.split())
    unit_match = re.search(r"All numbers in (\w+)[^.]*?except ([A-Z][A-Za-z]*(?:, ?[A-Z][A-Za-z]*)*)",
                           text)
    unit_statement = unit_match.group(0).strip() if unit_match else None
    scale = SCALE_WORDS.get(unit_match.group(1).lower()) if unit_match else None
    unscaled = ([w.strip() for w in unit_match.group(2).split(",")] if unit_match else [])
    disclaimer_match = re.search(r"Data powered by .*?source issuer\.", text)
    parser = _TableParser()
    parser.feed(section_html)
    periods: dict[str, dict[str, dict[str, float | None]]] = {}
    for panel, rows in parser.tables.items():
        if not rows:
            continue
        header, body = rows[0], rows[1:]
        labels = header[1:]
        table: dict[str, dict[str, float | None]] = {label: {} for label in labels}
        for row in body:
            if not row:
                continue
            name = row[0]
            for label, cell in zip(labels, row[1:]):
                table[label][name] = _number(cell)
        periods[panel.lower()] = table
    return {
        "unit_statement": unit_statement,
        "scale": scale,
        "unscaled_metrics": unscaled,
        "disclaimer": disclaimer_match.group(0) if disclaimer_match else None,
        "annual": periods.get("annual") or {},
        "quarterly": periods.get("quarterly") or {},
    }


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_snapshot(ticker: str, page_html: str, *, url: str | None = None,
                   retrieved_at: str | None = None) -> dict[str, Any]:
    """A self-verifying snapshot of one company page (stores only the Financials section)."""
    section = extract_financials_section(page_html)
    parsed = parse_financials_section(section)
    if not parsed["annual"]:
        raise SnapshotError(f"{ticker}: Financials section has no annual table")
    currency = "PKR" if "Rs." in page_html else None
    return {
        "schema_version": SCHEMA_VERSION,
        "source_id": SOURCE_ID,
        "source_name": SOURCE_NAME,
        "publisher": SOURCE_PUBLISHER,
        "ticker": ticker.upper(),
        "url": url or URL_TEMPLATE.format(ticker=ticker.upper()),
        "section_anchor": "#financials",
        "retrieved_at": retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "page_sha256": _sha256(page_html),
        "section_sha256": _sha256(section),
        "currency": currency,
        "currency_basis": ("inferred: the page quotes prices in 'Rs.'; the Financials table "
                           "does not state a currency") if currency else "not stated",
        "basis_stated": None,  # the page does not say consolidated or standalone
        **parsed,
        "section_html": section,
    }


def snapshot_path(ticker: str, root: Path | None = None) -> Path:
    return (root or SNAPSHOT_DIR) / f"{ticker.upper()}.json"


def save_snapshot(snapshot: dict[str, Any], root: Path | None = None) -> Path:
    path = snapshot_path(snapshot["ticker"], root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def load_snapshot(ticker: str, root: Path | None = None) -> dict[str, Any]:
    """Load and re-validate a stored snapshot. Raises SnapshotError, FileNotFoundError."""
    path = snapshot_path(ticker, root)
    try:
        snap = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, ValueError) as error:
        raise SnapshotError(f"snapshot {path.name} is unreadable: {error}") from error
    return validate_snapshot(snap, ticker)


def validate_snapshot(snap: Any, ticker: str) -> dict[str, Any]:
    if not isinstance(snap, dict) or snap.get("schema_version") != SCHEMA_VERSION:
        raise SnapshotError("not a PSX snapshot (schema_version missing or unsupported)")
    if str(snap.get("ticker") or "").upper() != ticker.upper():
        raise SnapshotError(f"snapshot is for {snap.get('ticker')!r}, not {ticker.upper()}")
    section = snap.get("section_html")
    if not isinstance(section, str) or _sha256(section) != snap.get("section_sha256"):
        raise SnapshotError("snapshot content does not match its recorded SHA-256 (altered or "
                            "truncated)")
    reparsed = parse_financials_section(section)
    if reparsed["annual"] != snap.get("annual"):
        raise SnapshotError("snapshot's parsed figures differ from its stored source section")
    if not snap.get("retrieved_at") or not snap.get("url"):
        raise SnapshotError("snapshot has no retrieval date or URL")
    return snap


def fetch_page(ticker: str, timeout: float = 30.0) -> str:
    """Download a live company page (only the snapshot command calls this)."""
    url = URL_TEMPLATE.format(ticker=ticker.upper())
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research client)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https host
        return response.read().decode("utf-8", "replace")


# --------------------------------------------------------------------------- comparison helpers
def _fy_year(period: str) -> int | None:
    m = re.fullmatch(r"FY(\d{4})", str(period or "").upper())
    return int(m.group(1)) if m else None


def _basis_group(basis: str | None) -> str | None:
    b = (basis or "").lower()
    if b in CONSOLIDATED:
        return "consolidated"
    if b in STANDALONE:
        return "standalone"
    return None


def _agrees(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance + 1e-6


def _source_value(snapshot: dict[str, Any], year: int, source_label: str) -> float | None:
    raw = ((snapshot.get("annual") or {}).get(str(year)) or {}).get(source_label)
    if raw is None:
        return None
    scale = 1.0 if source_label in (snapshot.get("unscaled_metrics") or []) else snapshot["scale"]
    return float(raw) * scale


def stage_b_candidates(rows: Iterable[dict[str, str]], ticker: str,
                       metric: str) -> list[dict[str, Any]]:
    """Every annual-report figure for ``metric`` in Stage B: all bases, current and comparative.

    These are what the annual reports say (same issuer), used only to explain a difference
    (basis, restatement); they are never counted as independent confirmation.
    """
    ingestion = str(FFI_ROOT / "data_ingestion")
    if ingestion not in sys.path:
        sys.path.insert(0, ingestion)
    import stage_b_loader  # noqa: WPS433 - FFI module, path added above

    wanted = STAGE_B_METRICS.get(metric)
    out = []
    for row in rows:
        if row.get("ticker") != ticker or row.get("standardized_metric_name") != wanted:
            continue
        if (row.get("report_frequency") or "annual") != "annual" or stage_b_loader.row_excluded(row):
            continue
        value, _ = stage_b_loader.row_value(row)
        if value is None:
            continue
        report_year = _fy_year(row.get("reporting_period"))
        if row.get("period_designation") == "current":
            figure_year = report_year
        else:
            label = row.get("comparative_period_label") or ""
            figure_year = int(label) if label.isdigit() else None
        if figure_year is None:
            continue
        out.append({
            "observation_id": row.get("observation_id"),
            "period": f"FY{figure_year}",
            "report": row.get("reporting_period"),
            "designation": row.get("period_designation"),
            "basis": row.get("reporting_basis"),
            "value": value,
            "restated": row.get("is_restated_comparative"),
            "pdf_path": row.get("source_pdf_relative_path"),
            "pdf_page": int(float(row["source_pdf_page_number"]))
            if (row.get("source_pdf_page_number") or "").replace(".", "", 1).isdigit() else None,
        })
    return out


def _pct(diff: float, base: float) -> float | None:
    return round(100.0 * diff / base, 4) if base else None


def _pct_text(diff: float | None, base: float | None) -> str:
    pct = _pct(diff, base) if diff is not None and base is not None else None
    return f"{pct:+.2f}%" if pct is not None else "n/a"


def _source_ref(snapshot: dict[str, Any] | None, ticker: str, year: int | None,
                label: str | None) -> dict[str, Any]:
    url = (snapshot or {}).get("url") or URL_TEMPLATE.format(ticker=ticker)
    return {
        "source_id": SOURCE_ID,
        "source_name": SOURCE_NAME,
        "publisher": SOURCE_PUBLISHER,
        "url": url,
        "document_reference": f"{url}{(snapshot or {}).get('section_anchor', '#financials')}"
                              + (f" - Annual table, column {year}, row '{label}'" if year and label else ""),
        "page": "Financials section (web page, no page number)",
        "retrieved_at": (snapshot or {}).get("retrieved_at"),
        "publication_date": None,  # the portal does not date its financials table
        "snapshot_sha256": (snapshot or {}).get("section_sha256"),
        "unit_statement": (snapshot or {}).get("unit_statement"),
        "currency": (snapshot or {}).get("currency"),
        "currency_basis": (snapshot or {}).get("currency_basis"),
        "basis_stated": (snapshot or {}).get("basis_stated"),
        "disclaimer": (snapshot or {}).get("disclaimer"),
    }


def _independent_evidence_id(snapshot: dict[str, Any] | None, ticker: str, year: int | None,
                             label: str | None) -> str | None:
    if not snapshot or year is None or label is None:
        return None
    slug = re.sub(r"[^A-Za-z]+", "", label)
    return f"PSXDPS:{ticker}:annual:{year}:{slug}:{snapshot['section_sha256'][:12]}"


# --------------------------------------------------------------------------- comparison
def compare_figure(record: dict[str, Any], *, ticker: str, report_basis: str | None,
                   snapshot: dict[str, Any] | None, snapshot_error: str | None,
                   candidates: list[dict[str, Any]], scope: str = "report",
                   abs_tolerance_units: float = DEFAULT_ABS_TOLERANCE_UNITS) -> list[dict[str, Any]]:
    """Compare one annual-report figure with the external source.

    Returns the result for the figure, plus (at most one) supplementary result when the source
    turns out to report the annual report's other basis for the same year.
    """
    metric, period = record.get("metric"), record.get("period")
    year = _fy_year(period)
    label = next((k for k, v in SOURCE_METRICS.items() if v == metric), None)
    primary = record.get("value")
    unit = record.get("unit") or "PKR"
    base = {
        "company": ticker,
        "fiscal_year": period,
        "metric": metric,
        "scope": scope,
        "primary_source": {
            "name": f"Annual report ({record.get('source') or 'issuer filing'})",
            "document_reference": record.get("pdf_path"),
            "page": record.get("pdf_page"),
            "statement": record.get("statement"),
            "label_in_source": record.get("label_in_source"),
            "basis": report_basis,
            "period_end": record.get("period_end"),
        },
        "original_evidence_id": record.get("evidence_id") or record.get("observation_id"),
        "original_observation_id": record.get("observation_id"),
        "primary_value": primary,
        "unit": unit,
        "currency": "PKR" if unit == "PKR" else unit,
        "reporting_period": period,
        "independent_value": None,
        "independent_value_as_published": None,
        "independent_unit": None,
        "independent_period": str(year) if year else None,
        "independent_evidence_id": None,
        "source_reference": _source_ref(snapshot, ticker, year, label),
        "difference": None,
        "pct_difference": None,
        "tolerance": None,
        "status": None,
        "reason_code": None,
        "explanation": None,
        "method": METHOD,
    }

    def done(status: str, code: str, why: str, **extra: Any) -> list[dict[str, Any]]:
        return [dict(base, status=status, reason_code=code, explanation=why, **extra)]

    if snapshot is None:
        return done(UNAVAILABLE, "source_document_invalid" if snapshot_error else "no_source_document",
                    snapshot_error or f"No PSX Data Portal snapshot is stored for {ticker}; run "
                    "the snapshot command to retrieve one.")
    if primary is None:
        return done(UNAVAILABLE, "no_primary_value", "The report has no value for this figure "
                    "(missing in the annual-report data), so there is nothing to compare.")
    if label is None:
        return done(UNAVAILABLE, "metric_not_published",
                    f"The PSX Data Portal does not publish {metric}.")
    if year is None:
        return done(PERIOD_MISMATCH, "period_not_annual",
                    f"{period} is not an annual period; the source publishes annual columns only.")
    if unit != "PKR" or snapshot.get("currency") != "PKR":
        return done(INSUFFICIENT, "currency_unconfirmed",
                    f"Cannot compare {unit} with a source whose currency is "
                    f"{snapshot.get('currency') or 'not stated'}; no conversion is attempted.")
    if not snapshot.get("scale"):
        return done(INSUFFICIENT, "unit_unknown",
                    "The source does not state its unit scale, so its numbers cannot be "
                    "converted to rupees without guessing.")
    published = ((snapshot.get("annual") or {}).get(str(year)) or {}).get(label)
    source_value = _source_value(snapshot, year, label)
    scale = 1.0 if label in (snapshot.get("unscaled_metrics") or []) else snapshot["scale"]
    tolerance = abs_tolerance_units * scale
    base.update(tolerance=tolerance,
                independent_unit=f"PKR ({snapshot.get('unit_statement') or 'scale stated'})",
                independent_evidence_id=_independent_evidence_id(snapshot, ticker, year, label))
    if source_value is None:
        years = sorted((snapshot.get("annual") or {}).keys())
        return done(UNAVAILABLE, "period_not_published",
                    f"The source publishes {label} for {', '.join(years) or 'no years'}; "
                    f"{year} is not available.", independent_evidence_id=None)
    diff = primary - source_value
    base.update(independent_value=source_value, independent_value_as_published=published,
                difference=diff, pct_difference=_pct(diff, source_value))
    if _agrees(primary, source_value, tolerance):
        return done(VERIFIED, "agrees_within_rounding",
                    f"The PSX Data Portal reports {published:,.0f} thousand ({source_value:,.0f} "
                    f"PKR) for {year}; the annual-report figure agrees within the source's "
                    f"rounding (±{tolerance:,.0f} PKR).")

    group = _basis_group(report_basis)
    same_year = [c for c in candidates if c["period"] == period]
    other_basis = [c for c in same_year if _basis_group(c["basis"]) not in (None, group)]
    match_other = next((c for c in other_basis if _agrees(c["value"], source_value, tolerance)), None)
    if match_other:
        supp_record = {
            "metric": metric, "period": period, "value": match_other["value"], "unit": "PKR",
            "evidence_id": match_other["observation_id"], "observation_id": match_other["observation_id"],
            "source": match_other["report"].replace("FY", "AR"), "pdf_path": match_other["pdf_path"],
            "pdf_page": match_other["pdf_page"],
            "statement": f"{match_other['basis'].title()} Statement of Profit or Loss",
            "period_end": record.get("period_end"),
        }
        supplementary = compare_figure(supp_record, ticker=ticker, report_basis=match_other["basis"],
                                       snapshot=snapshot, snapshot_error=None, candidates=[],
                                       scope="supplementary", abs_tolerance_units=abs_tolerance_units)
        for row in supplementary:
            row["explanation"] = (row["explanation"] + f" This is the annual report's "
                                  f"{match_other['basis']} figure, not the {report_basis} figure "
                                  "the report uses, so it does not count towards the report's trust.")
        return done(INSUFFICIENT, "basis_mismatch",
                    f"The source value ({source_value:,.0f} PKR) matches the annual report's "
                    f"{match_other['basis']} figure (observation {match_other['observation_id']}), "
                    f"not the {report_basis} figure this report uses. The source does not publish "
                    f"a {report_basis} figure, so this figure has no independent comparison.",
                    basis_matched=match_other["basis"]) + supplementary

    same_basis_other_report = [c for c in same_year if _basis_group(c["basis"]) == group
                               and c["observation_id"] != record.get("observation_id")
                               and not _agrees(c["value"], primary, tolerance)]
    match_restated = next((c for c in same_basis_other_report
                           if _agrees(c["value"], source_value, tolerance)), None)
    if match_restated:
        kind = "original filing" if match_restated["designation"] == "current" else "later comparative"
        return done(MISMATCH, "restated",
                    f"The source ({source_value:,.0f} PKR) agrees with the {kind} of {period} in "
                    f"{match_restated['report'].replace('FY', 'AR')} "
                    f"(observation {match_restated['observation_id']}), not with the value this "
                    f"report uses ({primary:,.0f} PKR): the figure was restated between filings. "
                    "The report's value is kept as published; it is not replaced.",
                    restated_match_observation_id=match_restated["observation_id"])

    for neighbour in (year - 1, year + 1):
        other = _source_value(snapshot, neighbour, label)
        if other is not None and _agrees(primary, other, tolerance):
            return done(PERIOD_MISMATCH, "matches_other_year",
                        f"The annual-report figure for {period} equals the source's {neighbour} "
                        f"value ({other:,.0f} PKR), not its {year} value ({source_value:,.0f} PKR): "
                        "the periods are misaligned (year label or fiscal year-end).",
                        matched_source_year=str(neighbour))

    other_basis_known = bool(other_basis)
    if group == "consolidated" and not other_basis_known:
        return done(INSUFFICIENT, "basis_unknown",
                    f"The source ({source_value:,.0f} PKR) differs from the consolidated figure by "
                    f"{_pct_text(diff, source_value)}. The source does not state its basis and the "
                    "annual report's standalone figure is not in the dataset, so the difference "
                    "cannot be told apart from a consolidated-vs-standalone difference.")
    checked = ", ".join(sorted({c["basis"] for c in same_year} | {report_basis or "report"}))
    return done(MISMATCH, "beyond_tolerance",
                f"The source reports {source_value:,.0f} PKR for {year}; the annual-report figure "
                f"is {primary:,.0f} PKR ({_pct_text(diff, source_value)} difference, beyond the "
                f"±{tolerance:,.0f} PKR rounding allowance). The source also differs from every "
                f"other annual-report figure for {period} in the dataset ({checked}). Capital "
                "Stake notes its figures may be standardized; review both documents.")


def _apply_inferred_basis(results: list[dict[str, Any]], records: list[dict[str, Any]], *,
                          ticker: str, report_basis: str | None, snapshot: dict[str, Any] | None,
                          rows: list[dict[str, str]],
                          abs_tolerance_units: float) -> list[dict[str, Any]]:
    """Use the other metric of the same year to tell which basis the source reports.

    The source never states its basis. When, for one year, another metric agrees exactly with
    the annual report's other-basis figure (and none agrees on the report's basis), the source
    reports that other basis for that year. A difference on the report's basis is then not a
    like-for-like comparison: it becomes Insufficient Evidence, and the other-basis figure is
    compared instead (supplementary, never counted towards trust). When another metric agrees
    on the report's own basis, an unexplained difference stands as a Mismatch.
    """
    group = _basis_group(report_basis)
    report_rows = [r for r in results if r["scope"] == "report"]
    other_years = {r["fiscal_year"] for r in report_rows if r["reason_code"] == "basis_mismatch"}
    same_years = {r["fiscal_year"] for r in report_rows if r["status"] == VERIFIED}
    out: list[dict[str, Any]] = []
    for row in results:
        year = row["fiscal_year"]
        if row["scope"] != "report" or row["status"] not in (MISMATCH, INSUFFICIENT):
            out.append(row)
            continue
        def sibling(code: str) -> dict[str, Any] | None:
            return next((r for r in report_rows if r["fiscal_year"] == year and r is not row
                         and r["reason_code"] == code), None)

        evidence = sibling("basis_mismatch")
        if (row["reason_code"] == "beyond_tolerance" and year in other_years
                and year not in same_years and evidence):
            matched_basis = evidence.get("basis_matched") or "other"
            record = next(r for r in records
                          if r.get("metric") == row["metric"] and r.get("period") == year)
            other = [c for c in stage_b_candidates(rows, ticker, row["metric"])
                     if c["period"] == year and c["designation"] == "current"
                     and _basis_group(c["basis"]) not in (None, group)]
            out.append(dict(
                row, status=INSUFFICIENT, reason_code="basis_mismatch_inferred",
                explanation=(
                    f"The source reports {matched_basis} figures for {year[2:]}: its "
                    f"{evidence['metric']} equals the annual report's {matched_basis} figure. "
                    f"This {report_basis} figure therefore has no like-for-like independent "
                    f"value (the {_pct_text(row['difference'], row['independent_value'])} difference includes the basis "
                    "difference). "
                    + ("The annual report's own " + matched_basis + " figure is compared below."
                       if other else "")),
                basis_matched=matched_basis))
            for cand in other[:1]:
                supp_record = dict(record, value=cand["value"], evidence_id=cand["observation_id"],
                                   observation_id=cand["observation_id"],
                                   pdf_path=cand["pdf_path"], pdf_page=cand["pdf_page"],
                                   statement=f"{cand['basis'].title()} Statement of Profit or Loss")
                for supp in compare_figure(supp_record, ticker=ticker, report_basis=cand["basis"],
                                           snapshot=snapshot, snapshot_error=None, candidates=[],
                                           scope="supplementary",
                                           abs_tolerance_units=abs_tolerance_units):
                    supp["explanation"] += (f" This is the annual report's {cand['basis']} figure "
                                            "(not used in this report); it does not count towards "
                                            "the report's trust.")
                    out.append(supp)
            continue
        evidence = sibling("agrees_within_rounding")
        if row["reason_code"] == "basis_unknown" and year not in other_years and evidence:
            out.append(dict(row, status=MISMATCH, reason_code="beyond_tolerance",
                            explanation=row["explanation"].split(" The source does not state")[0]
                            + f". For {year} the source's {evidence['metric']} agrees with this "
                            f"report's {report_basis} figure, so the source reports the same "
                            "basis and the difference is unexplained."))
            continue
        out.append(row)
    return out


def verify_company_year(ticker: str, period: str, cleaned: dict[str, Any], *,
                        stage_b_rows: Iterable[dict[str, str]] = (),
                        snapshot_root: Path | None = None,
                        snapshot: dict[str, Any] | None = None,
                        abs_tolerance_units: float = DEFAULT_ABS_TOLERANCE_UNITS) -> dict[str, Any]:
    """External-source verification for every comparable figure of one report.

    ``snapshot`` may be passed directly (tests); otherwise it is loaded from ``snapshot_root``.
    """
    ticker = ticker.upper()
    error = None
    if snapshot is None:
        try:
            snapshot = load_snapshot(ticker, snapshot_root)
        except FileNotFoundError:
            snapshot = None
        except SnapshotError as exc:
            snapshot, error = None, f"The stored PSX snapshot for {ticker} is invalid: {exc}"
    else:
        try:
            snapshot = validate_snapshot(snapshot, ticker)
        except SnapshotError as exc:
            snapshot, error = None, f"The PSX snapshot for {ticker} is invalid: {exc}"
    rows = list(stage_b_rows)
    report_basis = cleaned.get("basis")
    results: list[dict[str, Any]] = []
    records = [r for r in cleaned.get("records") or [] if r.get("metric") in REPORT_METRICS]
    records.sort(key=lambda r: (r.get("period") != period, r.get("period") or "", r.get("metric")))
    for record in records:
        results.extend(compare_figure(
            record, ticker=ticker, report_basis=report_basis, snapshot=snapshot,
            snapshot_error=error, candidates=stage_b_candidates(rows, ticker, record["metric"]),
            abs_tolerance_units=abs_tolerance_units))
    results = _apply_inferred_basis(results, records, ticker=ticker, report_basis=report_basis,
                                    snapshot=snapshot, rows=rows,
                                    abs_tolerance_units=abs_tolerance_units)
    report_rows = [r for r in results if r["scope"] == "report"]
    counts = {s: sum(1 for r in report_rows if r["status"] == s) for s in STATUSES}
    return {
        "entity": ticker,
        "period": period,
        "method": METHOD,
        "source": {
            "source_id": SOURCE_ID, "source_name": SOURCE_NAME, "publisher": SOURCE_PUBLISHER,
            "url": (snapshot or {}).get("url") or URL_TEMPLATE.format(ticker=ticker),
            "retrieved_at": (snapshot or {}).get("retrieved_at"),
            "snapshot_sha256": (snapshot or {}).get("section_sha256"),
            "available": snapshot is not None,
            "error": error,
            "live": False,
            "retrieval": "stored snapshot of the live page (no network access at report time)",
            "metrics_published": list(SOURCE_METRICS),
            "years_published": sorted(((snapshot or {}).get("annual") or {}).keys()),
            "disclaimer": (snapshot or {}).get("disclaimer"),
        },
        "report_basis": report_basis,
        "results": results,
        "summary": {
            "figures_checked": len(report_rows),
            "counts": counts,
            "supplementary_verified": sum(1 for r in results
                                          if r["scope"] == "supplementary" and r["status"] == VERIFIED),
            "metrics_without_external_source": sorted(
                {r.get("metric") for r in cleaned.get("records") or []} - set(REPORT_METRICS)),
        },
        "independence_note": (
            "Independent of FinSight's extraction: the values come from the PSX Data Portal, "
            "not from the annual-report PDF or Stage B. Both ultimately originate from the "
            "issuer's reported results, so agreement confirms the extraction, not the issuer's "
            "accounting."
        ),
    }


# --------------------------------------------------------------------------- CLI
def _cli(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Store PSX Data Portal snapshots (live download).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    fetch = sub.add_parser("fetch", help="download and store snapshots")
    fetch.add_argument("tickers", nargs="+")
    fetch.add_argument("--root", type=Path, default=SNAPSHOT_DIR)
    args = ap.parse_args(argv)
    failures = 0
    for ticker in args.tickers:
        try:
            snap = build_snapshot(ticker.upper(), fetch_page(ticker))
            path = save_snapshot(snap, args.root)
            print(f"{ticker.upper()}: saved {path.name} years={sorted(snap['annual'])}")
        except Exception as error:  # noqa: BLE001 - report every ticker, keep going
            failures += 1
            print(f"{ticker.upper()}: FAILED {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
