"""State Bank of Pakistan - Financial Statements Analysis of Non-Financial Listed Companies.

SBP's Statistics and Data Services Department compiles company-wise statements of every
non-financial PSX-listed company from their published annual accounts and releases them as a
workbook (one sheet, one row per line item, one column per fiscal year). It is a central-bank
statistical compilation, independent of FinSight's extraction and of the PSX Data Portal
(Capital Stake). What the workbook itself states, and what this module therefore treats as
*stated* metadata:

* Basis: "Un-consolidated accounts of companies are used for analysis" (Disclaimer note 1).
* Currency and unit: "Amount in Rs. '000" (data sheet header).
* Period: "This publication is based on Fiscal Year"; the contents sheet groups FY25 as the
  year-ends Jun-25, Mar-25, Dec-24 and Sep-24, i.e. FYyy = accounts closing between July of
  yy-1 and June of yy. Each company row carries its "Financial Year End" month, so the exact
  period end of every value is derived from published fields, not assumed.

A stated basis can still be wrong for a company (e.g. a consolidated figure under an
"un-consolidated" heading); the engine detects that as Basis Mismatch, it does not trust it.

Only extracted per-company rows are stored (``data/independent_sources/sbp_fsa/<edition>/``),
each value with its sheet cell reference, plus the SHA-256 of the whole workbook. Companies are
mapped to tickers through an explicit map (``company_map.json``) built from exact normalised
names and checked against the company's fiscal year-end month; ambiguous names are not mapped.
Standard library only (the .xlsx is read as zipped XML).
"""
from __future__ import annotations

import calendar
import hashlib
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

FFI_ROOT = Path(__file__).resolve().parents[1]
ROOT = FFI_ROOT / "data" / "independent_sources" / "sbp_fsa"
MAP_PATH = ROOT / "company_map.json"
SCHEMA_VERSION = 1
PROVIDER_ID = "sbp_fsa"
PROVIDER_NAME = ("State Bank of Pakistan - Financial Statements Analysis of Non-Financial "
                 "Listed Companies")
PUBLISHER = "State Bank of Pakistan, Statistics and Data Services Department"
LANDING_URL = ("https://www.sbp.org.pk/our-operations/publications/financial-statements-analysis-"
               "non-financial-companies-listed-on-pakistan-stock-exchange/428")

# Editions that were downloaded and tested. Newest first: the newest is the primary data
# version, older editions are used to detect revisions (restatements) between versions.
EDITIONS = {
    "FY20_FY25": "https://archive.sbp.org.pk/reports/annual/FSANFC/2025/FSA_NFC_FY20_FY25.xlsx",
    "FY19_FY24": "https://archive.sbp.org.pk/reports/annual/FSANFC/2024/FSA_NFC_FY19_FY24.xlsx",
}

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


class SbpError(ValueError):
    """A workbook or snapshot is unreadable, altered, or not an SBP FSA workbook."""


# --------------------------------------------------------------------------- xlsx (stdlib)
def _shared_strings(z: zipfile.ZipFile) -> list[str]:
    try:
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    return ["".join(t.text or "" for t in si.iter(_NS + "t")) for si in root.findall(_NS + "si")]


def _sheet_paths(z: zipfile.ZipFile) -> dict[str, str]:
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    targets = {r.get("Id"): r.get("Target") for r in rels}
    out = {}
    for sheet in wb.iter(_NS + "sheet"):
        target = targets.get(sheet.get(_REL + "id")) or ""
        out[sheet.get("name")] = "xl/" + target.lstrip("/").removeprefix("xl/")
    return out


def iter_rows(z: zipfile.ZipFile, sheet_path: str,
              strings: list[str]) -> Iterator[tuple[int, dict[str, Any]]]:
    """(row number, {column letter: value}) for every row, streaming."""
    for _, el in ET.iterparse(z.open(sheet_path)):
        if el.tag != _NS + "row":
            continue
        cells: dict[str, Any] = {}
        for c in el.findall(_NS + "c"):
            col = re.match(r"[A-Z]+", c.get("r") or "").group(0)
            v = c.find(_NS + "v")
            if v is None:
                inline = c.find(_NS + "is")
                val = "".join(t.text or "" for t in inline.iter(_NS + "t")) if inline is not None else None
            elif c.get("t") == "s":
                val = strings[int(v.text)]
            else:
                val = v.text
            if val not in (None, ""):
                cells[col] = val
        yield int(el.get("r")), cells
        el.clear()


# --------------------------------------------------------------------------- names / periods
def normalise_name(name: str) -> str:
    n = (name or "").lower().replace("&", " and ")
    n = re.sub(r"^\d+\s*-\s*", "", n)  # SBP prefixes an organisation code ("340178 - ")
    n = re.sub(r"[^a-z0-9]+", " ", n)  # punctuation and brackets only; their words are kept
    n = re.sub(r"\b(the|limited|ltd|company|co)\b", " ", n)
    return " ".join(n.split())


def period_end(fy_label: str, year_end_month: str) -> str | None:
    """Period end of an SBP column: FYyy = year-ends from July yy-1 to June yy."""
    m = re.fullmatch(r"FY(\d{2})", fy_label or "")
    try:
        month = list(calendar.month_abbr).index((year_end_month or "")[:3].title())
    except ValueError:
        return None
    if not m or month == 0:
        return None
    year = 2000 + int(m.group(1)) - (1 if month >= 7 else 0)
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()


# --------------------------------------------------------------------------- workbook parsing
def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_workbook(path: Path) -> dict[str, Any]:
    """Statements of every company in an FSA workbook, with cell references and metadata."""
    data = Path(path).read_bytes()
    try:
        z = zipfile.ZipFile(io.BytesIO(data))  # in memory: never holds the file open
        strings = _shared_strings(z)
        sheets = _sheet_paths(z)
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as error:
        raise SbpError(f"not a readable .xlsx workbook: {error}") from error
    data_sheet = next((n for n in sheets if n.upper().startswith("FSA_NFC")), None)
    if data_sheet is None:
        raise SbpError("workbook has no FSA_NFCs data sheet")
    notes_sheet = next((n for n in sheets if n.lower().startswith("disclaimer")), None)
    basis_statement = None
    if notes_sheet:
        for _, cells in iter_rows(z, sheets[notes_sheet], strings):
            for value in cells.values():
                if isinstance(value, str) and "consolidated accounts" in value.lower():
                    basis_statement = " ".join(value.split())
    title = unit_statement = org_col = item_col = month_col = None
    header: dict[str, str] = {}
    companies: dict[str, dict[str, Any]] = {}
    for rownum, cells in iter_rows(z, sheets[data_sheet], strings):
        if rownum < 5:
            for value in cells.values():
                if isinstance(value, str) and value.startswith("Financial Statements Analysis")                         and not title:
                    title = value.strip()
                if isinstance(value, str) and "Amount in" in value:
                    unit_statement = value.strip()
            if cells.get("A") == "Sectors":
                header = {col: v for col, v in cells.items() if re.fullmatch(r"FY\d{2}", str(v))}
                named = {str(v).strip(): col for col, v in cells.items()}
                org_col = named.get("Organization Name")
                item_col = named.get("Item Name")
                month_col = named.get("Financial Year End")  # absent in older editions
            continue
        if not header or not org_col or not item_col:
            raise SbpError("data sheet header has no 'Organization Name' / 'Item Name' columns")
        org = cells.get(org_col)
        if not org or org in (cells.get("A"), cells.get("B"), cells.get("C")):
            continue  # aggregate rows (sector totals) repeat the sector name as organisation
        item = " ".join(str(cells.get(item_col) or "").split())
        values = {}
        for col, fy in header.items():
            raw = cells.get(col)
            try:
                values[fy] = {"cell": f"{col}{rownum}", "value": float(raw)} if raw is not None else None
            except ValueError:
                values[fy] = {"cell": f"{col}{rownum}", "value": None, "text": raw}
        entry = companies.setdefault(org, {"organisation": org, "sector": cells.get("A"),
                                           "sub_sector": cells.get("B"),
                                           "year_end_month": cells.get(month_col) if month_col else None,
                                           "items": []})
        entry["items"].append({"row": rownum, "item": item, "values": values})
    if not header:
        raise SbpError("data sheet has no FYyy column header")
    return {"sha256": _sha256_bytes(data), "size": len(data), "sheet": data_sheet, "title": title,
            "unit_statement": unit_statement, "basis_statement": basis_statement,
            "fiscal_years": list(header.values()), "companies": companies}


def _unit_scale(unit_statement: str | None) -> float | None:
    s = (unit_statement or "").replace("’", "'")
    if re.search(r"Rs\.?\s*'?000\b|thousand", s, re.I):
        return 1000.0
    if re.search(r"million", s, re.I):
        return 1_000_000.0
    return None


def _currency(unit_statement: str | None) -> str | None:
    return "PKR" if re.search(r"\bRs\.?|\bPKR\b|rupee", unit_statement or "", re.I) else None


def _basis(statement: str | None) -> str | None:
    s = (statement or "").lower()
    if "un-consolidated" in s or "unconsolidated" in s:
        return "unconsolidated"
    if "consolidated" in s:
        return "consolidated"
    return None


# --------------------------------------------------------------------------- company matching
# Reviewed aliases for companies SBP lists under a former or variant name. An alias is only
# accepted when the year-end month agrees AND at least one SBP figure equals the company's own
# annual-report standalone figure exactly (``corroborate``), so a wrong alias cannot pass.
ALIASES = {
    "ILP": ("interloop pvt", "SBP lists Interloop under its former private-company style "
                             "'INTERLOOP (Pvt) Ltd.'"),
    "SEARL": ("searle formerly searle pakistan", "SBP lists 'The Searle Company Ltd. (formerly "
                                                 "Searle Pakistan Ltd.)'"),
}

# Reviewed identity matches where the Stage B dataset year-end month disagrees with SBP's
# published year-end. Mapping is allowed only with an explicit override: SBP's period ends are
# used for SBP comparisons; Stage B / FinSight values are never rewritten. Fertilizer peers
# EFERT and FATIMA are also December year-ends in SBP, matching FFC's SBP row.
YEAR_END_OVERRIDES = {
    "FFC": {
        "sbp_year_end_month": "Dec",
        "reason": (
            "Company identity matches SBP '360019 - Fauji Fertilizer Co. Ltd.' by normalised "
            "name. SBP states a December year-end; the Stage B dataset labels FFC rows with "
            "June period ends and FinSight currently marks FFC reports ineligible (unit "
            "conflicts on the cited PDF pages). SBP comparisons use SBP's December period "
            "ends only; Stage B CSV and PDFs are not modified."
        ),
    },
}


def build_company_map(companies: dict[str, dict[str, Any]],
                      tickers: dict[str, dict[str, Any]],
                      corroborate=None) -> dict[str, Any]:
    """Map tickers to SBP organisations by exact normalised name, checked by year-end month.

    ``tickers``: {ticker: {"name": ..., "year_end_month": "Jun"|None}}. A ticker is mapped only
    when exactly one organisation has the same normalised name (or a reviewed alias) and its
    year-end month agrees (or a reviewed YEAR_END_OVERRIDES entry documents the conflict).
    ``corroborate(ticker, organisation) -> int`` counts exact value matches with the annual
    report; aliases need at least one.
    """
    by_name: dict[str, list[str]] = {}
    for org in companies:
        by_name.setdefault(normalise_name(org), []).append(org)
    mapped, unmapped = {}, {}
    for ticker, info in sorted(tickers.items()):
        key = normalise_name(info.get("name") or "")
        candidates = by_name.get(key) or []
        how = "exact normalised name"
        if not candidates and ticker in ALIASES:
            candidates, how = by_name.get(ALIASES[ticker][0]) or [], f"reviewed alias: {ALIASES[ticker][1]}"
        if len(candidates) != 1:
            close = sorted(o for o in companies if key and key.split()[0] in normalise_name(o))[:5]
            unmapped[ticker] = {"name": info.get("name"),
                                "reason": "no exact name match" if not candidates
                                else "several organisations share the name",
                                "candidates": candidates or close}
            continue
        org = candidates[0]
        sbp_month = (companies[org].get("year_end_month") or "")[:3].title()
        ours = (info.get("year_end_month") or "")[:3].title()
        override = YEAR_END_OVERRIDES.get(ticker)
        year_end_conflict = None
        if ours and sbp_month and ours != sbp_month:
            if not override or override.get("sbp_year_end_month") != sbp_month:
                unmapped[ticker] = {"name": info.get("name"), "candidates": [org],
                                    "reason": f"year-end month differs (SBP {sbp_month}, dataset {ours})"}
                continue
            year_end_conflict = {
                "sbp": sbp_month, "stage_b_dataset": ours, "resolution": override["reason"],
            }
            how = f"{how}; reviewed year-end override (SBP {sbp_month} retained)"
        matches = corroborate(ticker, org) if corroborate else None
        if how.startswith("reviewed alias") and not matches:
            unmapped[ticker] = {"name": info.get("name"), "candidates": [org],
                                "reason": "alias not corroborated by any exact value match"}
            continue
        mapped[ticker] = {"organisation": org, "name": info.get("name"), "match": how,
                          "year_end_month_checked": bool(ours and sbp_month and not year_end_conflict),
                          "year_end_conflict": year_end_conflict,
                          "sbp_year_end_month": sbp_month or None,
                          "exact_value_matches_with_annual_report": matches}
    return {"schema_version": SCHEMA_VERSION, "mapped": mapped, "unmapped": unmapped}


# --------------------------------------------------------------------------- snapshots
def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def build_company_snapshot(ticker: str, workbook: dict[str, Any], organisation: str, *,
                           edition: str, url: str, retrieved_at: str,
                           last_modified: str | None,
                           year_end_month: str | None = None) -> dict[str, Any]:
    company = workbook["companies"][organisation]
    month = company["year_end_month"] or year_end_month
    content = {"organisation": organisation, "year_end_month": month,
               "year_end_month_source": "this edition" if company["year_end_month"]
               else "newest edition (this edition has no year-end column)",
               "sector": company["sector"], "sub_sector": company["sub_sector"],
               "items": company["items"]}
    return {
        "schema_version": SCHEMA_VERSION,
        "provider_id": PROVIDER_ID,
        "ticker": ticker.upper(),
        "edition": edition,
        "url": url,
        "landing_url": LANDING_URL,
        "retrieved_at": retrieved_at,
        "last_modified": last_modified,  # HTTP Last-Modified of the workbook, not a publication date
        "workbook_sha256": workbook["sha256"],
        "workbook_size": workbook["size"],
        "sheet": workbook["sheet"],
        "title": workbook["title"],
        "unit_statement": workbook["unit_statement"],
        "basis_statement": workbook["basis_statement"],
        "currency": _currency(workbook["unit_statement"]),
        "scale": _unit_scale(workbook["unit_statement"]),
        "basis": _basis(workbook["basis_statement"]),
        "fiscal_years": workbook["fiscal_years"],
        "content": content,
        "content_sha256": _sha256_bytes(_canonical(content).encode("utf-8")),
    }


def snapshot_path(ticker: str, edition: str, root: Path | None = None) -> Path:
    return (root or ROOT) / edition / f"{ticker.upper()}.json"


def save_snapshot(snap: dict[str, Any], root: Path | None = None) -> Path:
    path = snapshot_path(snap["ticker"], snap["edition"], root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(snap, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def validate_snapshot(snap: Any, ticker: str) -> dict[str, Any]:
    if not isinstance(snap, dict) or snap.get("schema_version") != SCHEMA_VERSION \
            or snap.get("provider_id") != PROVIDER_ID:
        raise SbpError("not an SBP FSA snapshot")
    if str(snap.get("ticker") or "").upper() != ticker.upper():
        raise SbpError(f"snapshot is for {snap.get('ticker')!r}, not {ticker.upper()}")
    content = snap.get("content")
    if not isinstance(content, dict) or \
            _sha256_bytes(_canonical(content).encode("utf-8")) != snap.get("content_sha256"):
        raise SbpError("snapshot content does not match its recorded SHA-256 (altered or truncated)")
    for key in ("url", "retrieved_at", "workbook_sha256", "edition"):
        if not snap.get(key):
            raise SbpError(f"snapshot has no {key}")
    return snap


def load_snapshot(ticker: str, edition: str, root: Path | None = None) -> dict[str, Any]:
    path = snapshot_path(ticker, edition, root)
    try:
        snap = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, ValueError) as error:
        raise SbpError(f"snapshot {edition}/{path.name} is unreadable: {error}") from error
    return validate_snapshot(snap, ticker)


def load_company_map(path: Path | None = None) -> dict[str, Any]:
    try:
        return json.loads((path or MAP_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"mapped": {}, "unmapped": {}}


# --------------------------------------------------------------------------- CLI (live download)
def _download(url: str, dest: Path) -> tuple[Path, str | None]:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research client)"})
    with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310 - fixed https host
        dest.write_bytes(response.read())
        return dest, response.headers.get("Last-Modified")


def _registry_tickers() -> dict[str, dict[str, Any]]:
    sys.path.insert(0, str(FFI_ROOT / "data_ingestion"))
    import stage_b_loader  # noqa: WPS433

    registry = json.loads(stage_b_loader.REGISTRY_PATH.read_text(encoding="utf-8"))
    months: dict[str, str] = {}
    for row in stage_b_loader.load_rows():
        end = row.get("fiscal_year_end_date") or ""
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", end):
            months.setdefault(row["ticker"], calendar.month_abbr[int(end[5:7])])
    return {c["ticker"]: {"name": c.get("name"), "year_end_month": months.get(c["ticker"])}
            for c in registry.get("companies") or []}


def corroboration_count(ticker: str, company: dict[str, Any]) -> int:
    """Exact (±1 thousand) matches between SBP Sales / profit after tax and the annual report."""
    sys.path.insert(0, str(FFI_ROOT / "data_ingestion"))
    import stage_b_loader  # noqa: WPS433

    items = {"revenue": "1. Sales", "profit_after_tax": "12. Profit / (loss) after tax (F10-F11)"}
    sbp_values = set()
    for item in company["items"]:
        if item["item"] in items.values():
            for cell in item["values"].values():
                if cell and cell.get("value") is not None:
                    sbp_values.add(round(cell["value"]))
    count = 0
    for row in stage_b_loader.load_rows():
        if row.get("ticker") != ticker or row.get("standardized_metric_name") not in items:
            continue
        value, _ = stage_b_loader.row_value(row)
        if value is not None and any(abs(value / 1000 - v) <= 1 for v in sbp_values):
            count += 1
    return count


def build_all(workbooks: dict[str, tuple[Path, str | None]], root: Path | None = None,
              retrieved_at: str | None = None) -> dict[str, Any]:
    """Build the company map (from the newest edition) and every company's snapshots."""
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    parsed = {ed: (read_workbook(p), lm) for ed, (p, lm) in workbooks.items()}
    newest = next(iter(parsed))
    tickers = _registry_tickers()
    newest_companies = parsed[newest][0]["companies"]
    cmap = build_company_map(newest_companies, tickers,
                             corroborate=lambda t, org: corroboration_count(t, newest_companies[org]))
    cmap["built_from_edition"] = newest
    cmap["built_at"] = retrieved_at
    written = 0
    for ed, (wb, last_modified) in parsed.items():
        for ticker, m in cmap["mapped"].items():
            if m["organisation"] not in wb["companies"]:
                continue
            save_snapshot(build_company_snapshot(
                ticker, wb, m["organisation"], edition=ed, url=EDITIONS[ed],
                retrieved_at=retrieved_at, last_modified=last_modified,
                year_end_month=newest_companies[m["organisation"]]["year_end_month"]), root)
            written += 1
    (root or ROOT).mkdir(parents=True, exist_ok=True)
    ((root or ROOT) / "company_map.json").write_text(json.dumps(cmap, indent=1), encoding="utf-8")
    return {"mapped": len(cmap["mapped"]), "unmapped": sorted(cmap["unmapped"]), "snapshots": written}


def _cli(argv: list[str]) -> int:
    import argparse
    import tempfile

    ap = argparse.ArgumentParser(description="Download SBP FSA workbooks and store company snapshots.")
    ap.add_argument("cmd", choices=["fetch"])
    ap.add_argument("--from-dir", type=Path, help="use already-downloaded workbooks in this folder")
    args = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        books = {}
        for edition, url in EDITIONS.items():
            name = url.rsplit("/", 1)[-1]
            if args.from_dir and (args.from_dir / name).exists():
                books[edition] = (args.from_dir / name, None)
            else:
                books[edition] = _download(url, Path(tmp) / name)
        print(json.dumps(build_all(books), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
