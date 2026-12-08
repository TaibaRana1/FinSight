"""Independent verification of report claims against the original annual-report PDF.

Why this exists
---------------
The report is written from Stage B observations, and the reference store reuses the same
Stage B values for current-year figures. Checking a claim against that store only proves the
writer copied the extracted value correctly (circular verification). If extraction recorded
PKR 207 billion where the PDF prints PKR 217 billion, the old verifier still says Supported.

What this module does
---------------------
For every numerical claim it re-reads the figure from the original PDF:

1. The claim's metric, period and evidence ID are resolved to the generation fact. That fact is
   used ONLY as a locator: which PDF, which page, which line-item label. Its numeric value is
   never used as the reference.
2. The cited PDF page is read with pypdf (layout mode first, plain text as fallback).
3. Identity checks: the PDF must belong to the run's company and to the expected filing year,
   the page must carry the expected statement title and reporting basis (consolidated vs
   unconsolidated), and its column header must contain the claim's year.
4. The line whose label equals the source label is parsed; the figure is taken from the column
   whose header year equals the claim period. Note references are dropped; a line with an
   unexpected number of figures, or two matching lines with different figures, is ambiguous.
5. The page's declared unit (Rupees / thousand / million) is applied. A page declaring both
   thousand and million is ambiguous.
6. The PDF value is compared with the claim using the claim's own rounding tolerance.
   Ratios and growth rates are recomputed in Python from PDF-read inputs.

Outcomes: Supported, Contradicted, Unverifiable. Anything not located unambiguously is
Unverifiable, never Supported. No LLM is used. No value is invented: every PDF value carries
the line text it was read from.

Independence classes (per claim, after merging with the reference-store result):
    independent_pdf       the figure(s) were read from the original PDF and compared
    limited_independence  only the Stage B / curated reference agreed (same extracted data)
    unverifiable          neither check could confirm the claim
"""
from __future__ import annotations

import hashlib
import io
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Callable

FFI_ROOT = Path(__file__).resolve().parents[1]
for _p in (FFI_ROOT, FFI_ROOT / "initial_verification"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from rules import (  # noqa: E402
    COMPUTED_METRIC_KEYS,
    SOURCE_FACT_KEYS,
    STATUS_CONTRADICTED,
    STATUS_SUPPORTED,
    STATUS_UNVERIFIABLE,
    claim_to_canonical,
    expected_to_claim_unit,
    normalize_metric_key,
    tolerance_for_claim,
)
from run_context import get_context  # noqa: E402

METHOD_VERSION = "pdf_line_item_v2"

INDEPENDENT_PDF = "independent_pdf"
LIMITED = "limited_independence"
UNVERIFIABLE = "unverifiable"
# A verdict that needed a Stage B figure for an input the PDF could not supply. Never counted
# as independent PDF evidence.
MIXED = "mixed_evidence"

PL_METRICS = {"Revenue", "CostOfRevenue", "GrossProfit", "NetIncome", "OperatingProfit"}
FP_METRICS = {"CurrentAssets", "CurrentLiabilities", "TotalLiabilities", "TotalEquity",
              "TotalAssets", "NonCurrentLiabilities"}
STATEMENT_KEYWORDS = {
    "profit_or_loss": ("profit or loss", "profit and loss", "income statement"),
    "financial_position": ("financial position", "balance sheet"),
}
SCALES = {"absolute": 1.0, "thousand": 1_000.0, "million": 1_000_000.0}

# Ratio / growth recomputation from PDF-read inputs (same formulas as data_processing/metrics.py).
RATIO_INPUTS = {
    "GrossProfitMargin": ("GrossProfit", "Revenue"),
    "NetProfitMargin": ("NetIncome", "Revenue"),
    "DebtToEquity": ("TotalLiabilities", "TotalEquity"),
    "CurrentRatio": ("CurrentAssets", "CurrentLiabilities"),
}
PERCENT_RATIOS = {"GrossProfitMargin", "NetProfitMargin"}
GROWTH_INPUT = {"RevenueGrowth": "Revenue", "NetProfitGrowth": "NetIncome"}


# --------------------------------------------------------------------------- PDF access
def _safe_relpath(relpath: str) -> str | None:
    text = str(relpath or "").replace("\\", "/").lstrip("/")
    pure = PurePosixPath(text)
    if not text or any(part in {"..", ""} for part in pure.parts) or pure.suffix.lower() != ".pdf":
        return None
    return str(pure)


def default_resolver(relpath: str) -> bytes | None:
    """Bytes of a cited PDF, or None. Stage B PDFs: data/raw on disk or data.zip (read-only).
    Curated SYS PDFs: files under the Final-iteration data/ folder. Nothing else is opened."""
    safe = _safe_relpath(relpath)
    if safe is None:
        return None
    if safe.startswith("data/raw/"):
        from data_ingestion import pdf_evidence  # noqa: WPS433

        return pdf_evidence.read_pdf_bytes(safe)
    if safe.startswith("data/"):
        path = (FFI_ROOT / safe).resolve()
        data_root = (FFI_ROOT / "data").resolve()
        if data_root in path.parents and path.is_file():
            return path.read_bytes()
    return None


class PdfPageSource:
    """Cached page-text access. ``resolver(relpath) -> bytes | None`` is injectable for tests."""

    def __init__(self, resolver: Callable[[str], bytes | None] | None = None) -> None:
        self.resolver = resolver or default_resolver
        self._readers: dict[str, Any] = {}
        self._sha: dict[str, str | None] = {}
        self._text: dict[tuple[str, int, str], str | None] = {}

    def _reader(self, relpath: str):
        if relpath not in self._readers:
            data = self.resolver(relpath)
            reader = None
            if data is not None:
                import logging

                from pypdf import PdfReader  # noqa: WPS433

                logging.getLogger("pypdf").setLevel(logging.ERROR)
                reader = PdfReader(io.BytesIO(data))
                self._sha[relpath] = hashlib.sha256(data).hexdigest()
            else:
                self._sha[relpath] = None
            self._readers[relpath] = reader
        return self._readers[relpath]

    def available(self, relpath: str) -> bool:
        return self._reader(relpath) is not None

    def sha256(self, relpath: str) -> str | None:
        self._reader(relpath)
        return self._sha.get(relpath)

    def page_count(self, relpath: str) -> int | None:
        reader = self._reader(relpath)
        return None if reader is None else len(reader.pages)

    def page_text(self, relpath: str, page: int, mode: str = "layout") -> str | None:
        key = (relpath, int(page), mode)
        if key not in self._text:
            reader = self._reader(relpath)
            if reader is None or page < 1 or page > len(reader.pages):
                self._text[key] = None
            else:
                pg = reader.pages[page - 1]
                try:
                    text = pg.extract_text(extraction_mode="layout") if mode == "layout" \
                        else pg.extract_text()
                except Exception:  # noqa: BLE001 - a broken page is "not readable", not a crash
                    text = None
                self._text[key] = text or ""
        return self._text[key]


_DEFAULT_SOURCE: PdfPageSource | None = None


def default_source() -> PdfPageSource:
    global _DEFAULT_SOURCE  # noqa: PLW0603 - process-wide page cache
    if _DEFAULT_SOURCE is None:
        _DEFAULT_SOURCE = PdfPageSource()
    return _DEFAULT_SOURCE


# --------------------------------------------------------------------------- page parsing
_YEAR = re.compile(r"(?<![\d,.])((?:19|20)\d{2})(?![\d,]|\.\d)")
_NUM = re.compile(r"\((?:\d[\d,]*(?:\.\d+)?)\)|-?\d[\d,]*(?:\.\d+)?|(?<!\S)[-–—](?!\S)")
_THOUSAND = re.compile(r"in\s+thousands?|['‘’`´]\s?000|\(\s*000\s*\)|rupees\s+000|rs\.?\s*000|000s\b", re.I)
_MILLION = re.compile(r"in\s+millions?|rupees\s+million|pkr\s+million|rs\.?\s*(?:in\s+)?mn\b|"
                      r"\(\s*rs\.?\s*m\s*\)|in\s+mn\b", re.I)
_ABSOLUTE = re.compile(r"\brupees\b|\brs\b\.?|\bpkr\b", re.I)
_CONSOLIDATED = re.compile(r"(?<!un)consolidated", re.I)
_UNCONSOLIDATED = re.compile(r"unconsolidated|\bseparate\b|standalone|stand-alone", re.I)


def normalise_label(text: str) -> str:
    text = (text or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def detect_unit(page_text: str) -> tuple[str | None, str]:
    """('thousand' | 'million' | 'absolute' | None, explanation)."""
    thousand = bool(_THOUSAND.search(page_text))
    million = bool(_MILLION.search(page_text))
    if thousand and million:
        return None, "page declares both thousand and million: unit ambiguous"
    if thousand:
        return "thousand", "page declares amounts in thousands"
    if million:
        return "million", "page declares amounts in millions"
    if _ABSOLUTE.search(page_text):
        return "absolute", "page declares amounts in Rupees (no thousand/million scale)"
    return None, "no unit declaration found on page"


def detect_basis(page_text: str) -> str | None:
    """'consolidated', 'unconsolidated' or None (no basis wording on the page)."""
    if _UNCONSOLIDATED.search(page_text):
        return "unconsolidated"
    if _CONSOLIDATED.search(page_text):
        return "consolidated"
    return None


_MONTHS = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
_DATE_YEAR = re.compile(rf"{_MONTHS}\s*\d{{0,2}},?\s*((?:19|20)\d{{2}})", re.I)
_GLUED_YEARS = re.compile(r"(?<!\d)((?:19|20)\d{2})((?:19|20)\d{2})(?!\d)")


def _header_line_years(line: str) -> list[str]:
    """Column-header years on a line, in order. Years inside a date phrase ('30 June 2025')
    are not column headers. Two consecutive years printed without a space ('20252024') are
    split, only when they are consecutive years."""
    text = _DATE_YEAR.sub(lambda m: " " * len(m.group(0)), line)
    text = _GLUED_YEARS.sub(
        lambda m: f"{m.group(1)} {m.group(2)}" if int(m.group(1)) - int(m.group(2)) == 1 else m.group(0),
        text)
    return _YEAR.findall(text)


def header_years(page_text: str) -> list[str] | None:
    """Column years from the first header-like line (>= 2 distinct years and no amounts)."""
    for line in page_text.splitlines():
        years = _header_line_years(line)
        if len(years) < 2 or len(set(years)) != len(years):
            continue
        others = [m.group(0) for m in _NUM.finditer(line) if m.group(0) not in years
                  and not re.fullmatch(r"[-–—]", m.group(0))]
        if any("," in o for o in others):
            continue  # a data line that happens to contain years, e.g. "(2024: 1,100,000)"
        return years
    return None


def parse_amount(token: str) -> float | None:
    token = token.strip()
    if re.fullmatch(r"[-–—]", token):
        return None
    negative = token.startswith("(") and token.endswith(")")
    core = token.strip("()").replace(",", "")
    try:
        value = float(core)
    except ValueError:
        return None
    return -abs(value) if negative else value


def _is_note_ref(token: str) -> bool:
    return bool(re.fullmatch(r"\d{1,3}(?:\.\d{1,2})?", token))


@dataclass
class LineRead:
    ok: bool
    reason: str
    value: float | None = None  # in page units, sign as printed
    value_text: str | None = None
    line: str | None = None
    columns: list[str] = field(default_factory=list)


def split_line(line: str) -> tuple[str, list[str]]:
    """(label text, trailing figures). Figures are the run of numeric tokens at the end of the
    line separated only by whitespace, so a ' - ' or a digit inside the label stays in the label."""
    tokens = list(_NUM.finditer(line))
    if not tokens or line[tokens[-1].end():].strip():
        return line, []
    start = len(tokens) - 1
    while start > 0 and not line[tokens[start - 1].end():tokens[start].start()].strip():
        start -= 1
    run = tokens[start:]
    # A leading dash in the run is a nil figure only if it is not glued to the label text.
    return line[:run[0].start()], [m.group(0) for m in run]


# Only these section headings may be resolved by the unlabelled-subtotal rule. Grand totals
# (total assets / liabilities / equity) must have a labelled line: a broad heading such as
# "ASSETS" is followed first by the non-current subtotal, not the grand total.
SUBTOTAL_SECTIONS = {"current assets", "current liabilities", "non current assets",
                     "non current liabilities"}


def _subtotal_heading(target: str) -> str | None:
    """'total current assets' / 'current assets total' -> 'current assets' (sections only)."""
    heading = None
    if target.startswith("total "):
        heading = target[len("total "):]
    elif target.endswith(" total"):
        heading = target[: -len(" total")]
    return heading if heading in SUBTOTAL_SECTIONS else None


def _column_value(values: list[str], columns: list[str], year: str) -> tuple[bool, float]:
    """(ok, value) for one item line; a nil dash counts as 0."""
    if len(values) == len(columns) + 1 and _is_note_ref(values[0]):
        values = values[1:]
    if len(values) != len(columns):
        return False, 0.0
    amount = parse_amount(values[columns.index(year)])
    return True, amount or 0.0


def _grand_total_assets(page_text: str, year: str, columns: list[str],
                        lines: list[tuple[str, str, list[str]]]) -> LineRead | None:
    """Unlabelled total-assets line, accepted only through the balance-sheet identity.

    Many statements print total assets as a bare figure line after the current-assets subtotal.
    It is read only when the non-current and current assets subtotals are both read (each must
    equal the sum of its items) and the FIRST figure line after the current-assets subtotal is
    unlabelled and equals their sum. Any labelled line in between (e.g. assets held for sale)
    means the identity cannot be checked, so nothing is read.
    """
    nca = read_line_item(page_text, "Total non current assets", year)
    ca = read_line_item(page_text, "Total current assets", year)
    if not (nca.ok and ca.ok) or nca.value is None or ca.value is None:
        return None
    want = nca.value + ca.value
    ca_line, seen_ca = " ".join((ca.line or "").split()), False
    for line, text_label, values in lines:
        if not seen_ca:
            seen_ca = bool(values) and " ".join(line.split()) == ca_line
            continue
        if not values:
            continue
        if normalise_label(text_label):
            return None
        if len(values) == len(columns) + 1 and _is_note_ref(values[0]):
            values = values[1:]
        if len(values) != len(columns):
            return None
        text = values[columns.index(year)]
        value = parse_amount(text)
        if value is None or abs(value - want) > 1.0:
            return None
        return LineRead(True, f"unlabelled grand total = non-current assets subtotal "
                              f"{nca.value_text} + current assets subtotal {ca.value_text}",
                        value=value, value_text=text, line=" ".join(line.split()), columns=columns)
    return None


def read_line_item(page_text: str, label: str, year: str) -> LineRead:
    """Find the line labelled ``label`` and return the figure in the ``year`` column.

    Located by exact (normalised) label, or a label wrapped over two lines. For a 'Total X'
    label with no such line, the subtotal rule applies: the first unlabelled figure line after
    the section heading 'X' (once at least one itemised line has been seen) is the subtotal.
    """
    columns = header_years(page_text)
    if not columns:
        return LineRead(False, "column years not identified on page")
    if year not in columns:
        return LineRead(False, f"page columns are {columns}; claim year {year} is not one of them",
                        columns=columns)
    target = normalise_label(label)
    if not target:
        return LineRead(False, "no source label to locate the line item", columns=columns)
    lines = [(ln, *split_line(ln)) for ln in page_text.splitlines()]
    candidates: list[tuple[str, list[str]]] = []
    pending_label = ""
    for line, text_label, values in lines:
        if not values:
            pending_label = normalise_label(text_label)
            continue
        line_label = normalise_label(text_label)
        if line_label == target or (pending_label and f"{pending_label} {line_label}".strip() == target):
            candidates.append((line.strip(), values))
        pending_label = ""
    heading = _subtotal_heading(target)
    if not candidates and heading:
        in_section, items, item_sum, items_ok = False, 0, 0.0, True
        for line, text_label, values in lines:
            norm = normalise_label(text_label)
            if not values and norm == heading:
                in_section, items, item_sum, items_ok = True, 0, 0.0, True
                continue
            if not in_section:
                continue
            if values and norm:
                items += 1
                ok, amount = _column_value(values, columns, year)
                items_ok = items_ok and ok
                item_sum += amount
            elif values and not norm and items:
                ok, subtotal = _column_value(values, columns, year)
                if not (ok and items_ok):
                    return LineRead(False, f"'{heading}' subtotal: item lines do not parse into "
                                           f"{len(columns)} columns: ambiguous", columns=columns)
                if abs(subtotal - item_sum) > max(1.0, items * 1.0):
                    return LineRead(False, f"'{heading}' subtotal {values} does not equal the sum "
                                           f"of its {items} item lines ({item_sum:,.0f}): not used",
                                    columns=columns)
                candidates.append((line.strip(), values))
                break
            elif not values and norm and items:
                break  # next section started without an unlabelled subtotal
    if not candidates and target == "total assets":
        grand = _grand_total_assets(page_text, year, columns, lines)
        if grand is not None:
            return grand
    if not candidates:
        return LineRead(False, f"line item '{label}' not found on page", columns=columns)
    reads: list[tuple[str, str]] = []
    for line, values in candidates:
        if len(values) == len(columns) + 1 and _is_note_ref(values[0]):
            values = values[1:]
        if len(values) != len(columns):
            return LineRead(False, f"line '{line}' has {len(values)} figures for {len(columns)} "
                                   "columns: ambiguous", line=line, columns=columns)
        reads.append((line, values[columns.index(year)]))
    texts = {t for _, t in reads}
    if len(texts) > 1:
        return LineRead(False, f"{len(reads)} lines labelled '{label}' with different figures "
                               f"{sorted(texts)}: ambiguous", columns=columns)
    line, text = reads[0]
    line = " ".join(line.split())  # layout mode pads columns with runs of spaces
    value = parse_amount(text)
    if value is None:
        return LineRead(False, f"figure '{text}' in the {year} column is not a number (nil/dash)",
                        line=line, columns=columns)
    return LineRead(True, "located", value=value, value_text=text, line=line, columns=columns)


# --------------------------------------------------------------------------- locating facts
def _fy(text: str | None) -> int | None:
    m = re.search(r"(\d{4})", str(text or ""))
    return int(m.group(1)) if m else None


def _doc_year_from_path(relpath: str) -> int | None:
    name = PurePosixPath(relpath).name
    m = re.fullmatch(r"FY(\d{4})\.pdf", name, re.I)
    if m:
        return int(m.group(1))
    years = set(re.findall(r"(?<!\d)(20\d{2})(?!\d)", name))
    return int(years.pop()) if len(years) == 1 else None


def _company_matches(relpath: str, ticker: str, name: str | None) -> bool:
    parts = PurePosixPath(relpath).parts
    if relpath.startswith("data/raw/"):
        return ticker in parts
    fname = normalise_label(PurePosixPath(relpath).name)
    if name and normalise_label(name) and normalise_label(name) in fname:
        return True
    return bool(re.search(rf"\b{re.escape(ticker.lower())}\b", fname))


@dataclass
class Locator:
    metric: str
    period: str
    pdf_path: str | None
    page: int | None
    label: str | None
    doc_year: int | None  # filing that must hold the figure
    value_basis: str  # 'current' | 'restated' | 'original'
    stage_b_value: float | None = None
    derived: dict[str, Any] | None = None
    problem: str | None = None


def _sources(cleaned: dict[str, Any]) -> dict[str, Any]:
    return cleaned.get("sources") or {}


def locate_fact(cleaned: dict[str, Any], metric: str, period: str, *, value_basis: str | None,
                cur_year: int) -> Locator:
    """Where the original figure is printed. The Stage B / curated value is kept only for the
    extraction-error diagnostic, never as the reference."""
    year = _fy(period)
    block = (cleaned.get("periods") or {}).get(period) or {}
    fld = (block.get("fields") or {}).get(metric) or {}
    basis = "original" if value_basis == "original" else ("current" if year == cur_year else "restated")
    if basis == "original":
        cross = block.get("cross_check_vs_AR2024_original") or block.get("restatement_metadata") or {}
        entry = ((cross.get("matches") or {}).get(metric) or (cross.get("differences") or {}).get(metric) or {})
        src = (_sources(cleaned).get(cross.get("source") or "") or {}).get("file")
        page = entry.get("original_pdf_page") or (
            cross.get("pl_pdf_page") if metric in PL_METRICS else cross.get("sofp_pdf_page"))
        return Locator(metric, period, entry.get("original_pdf_path") or src, page,
                       fld.get("label_in_source"), year, "original",
                       stage_b_value=entry.get("ar2024_original"),
                       problem=None if entry else f"no original-filing figure recorded for {period} {metric}")
    if not fld:
        return Locator(metric, period, None, None, None, cur_year, basis,
                       problem=f"no {period} {metric} fact in the evidence store")
    pdf_path = fld.get("pdf_path") or (_sources(cleaned).get(fld.get("source") or "") or {}).get("file")
    derived = None
    if fld.get("derived") or fld.get("components"):
        comps = fld.get("components") or {}
        formula = str(fld.get("formula") or fld.get("derivation") or "")
        op = "subtract" if "-" in formula and "+" not in formula else "sum"
        derived = {"components": list(comps), "op": op, "formula": fld.get("formula") or " + ".join(comps)}
    return Locator(metric, period, pdf_path, fld.get("pdf_page"), fld.get("label_in_source"),
                   cur_year, basis, stage_b_value=fld.get("value"), derived=derived)


# --------------------------------------------------------------------------- fact reading
@dataclass
class FactRead:
    ok: bool
    metric: str
    period: str
    reason: str
    value_pkr: float | None = None
    unit: str | None = None
    scale: float | None = None
    pdf_path: str | None = None
    pdf_page: int | None = None
    statement: str | None = None
    page_basis: str | None = None
    line: str | None = None
    value_text: str | None = None
    extraction_mode: str | None = None
    value_basis: str | None = None
    stage_b_value: float | None = None
    components: list[dict[str, Any]] | None = None
    pdf_sha256: str | None = None
    rejected_evidence: bool = False
    derived_op: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out = {k: v for k, v in self.__dict__.items() if v is not None}
        out["pdf_filename"] = PurePosixPath(self.pdf_path).name if self.pdf_path else None
        return out


class PdfFactReader:
    def __init__(self, source: PdfPageSource, *, ticker: str, name: str | None,
                 expected_basis: str | None) -> None:
        self.source = source
        self.ticker = ticker
        self.name = name
        self.expected_basis = (expected_basis or "").lower() or None
        self._cache: dict[tuple, FactRead] = {}

    def read(self, cleaned: dict[str, Any], loc: Locator) -> FactRead:
        key = (loc.metric, loc.period, loc.value_basis, loc.pdf_path, loc.page)
        if key not in self._cache:
            self._cache[key] = self._read(cleaned, loc)
        return self._cache[key]

    def _fail(self, loc: Locator, reason: str, *, rejected: bool = False, **extra: Any) -> FactRead:
        return FactRead(False, loc.metric, loc.period, reason, pdf_path=loc.pdf_path,
                        pdf_page=loc.page, value_basis=loc.value_basis,
                        stage_b_value=loc.stage_b_value, rejected_evidence=rejected, **extra)

    def _read(self, cleaned: dict[str, Any], loc: Locator) -> FactRead:
        if loc.problem:
            return self._fail(loc, loc.problem)
        if loc.derived:
            return self._read_derived(cleaned, loc)
        if not loc.pdf_path or not loc.page:
            return self._fail(loc, "no PDF path/page recorded for this figure")
        relpath = _safe_relpath(loc.pdf_path)
        if relpath is None:
            return self._fail(loc, f"evidence path '{loc.pdf_path}' is not an allowed PDF path",
                              rejected=True)
        if not _company_matches(relpath, self.ticker, self.name):
            return self._fail(loc, f"evidence PDF '{relpath}' does not belong to {self.ticker}: "
                                   "evidence rejected", rejected=True)
        doc_year = _doc_year_from_path(relpath)
        if doc_year is None or doc_year != loc.doc_year:
            return self._fail(loc, f"evidence PDF '{relpath}' is the FY{doc_year} filing, expected "
                                   f"the FY{loc.doc_year} filing for a {loc.value_basis} "
                                   f"{loc.period} figure: evidence rejected", rejected=True)
        if not self.source.available(relpath):
            return self._fail(loc, f"original PDF '{relpath}' is not available on this machine")
        statement_type = "profit_or_loss" if loc.metric in PL_METRICS else "financial_position"
        keywords = STATEMENT_KEYWORDS[statement_type]
        failures: list[str] = []
        for mode in ("layout", "plain"):
            text = self.source.page_text(relpath, int(loc.page), mode)
            if text is None:
                return self._fail(loc, f"page {loc.page} is outside '{relpath}'")
            title_text, title_page = text, int(loc.page)
            if not any(k in text.lower() for k in keywords):
                # Two-page statements (assets | equity and liabilities) often print the title on
                # one half only. Accept the cited page only if an adjacent page carries the title
                # and the cited page has the same column-year header.
                title_text = None
                for adj in (int(loc.page) - 1, int(loc.page) + 1):
                    adj_text = self.source.page_text(relpath, adj, mode)
                    if adj_text and any(k in adj_text.lower() for k in keywords) and \
                            header_years(adj_text) == header_years(text):
                        title_text, title_page = adj_text, adj
                        break
                if title_text is None:
                    failures.append(f"page {loc.page} does not carry a "
                                    f"{statement_type.replace('_', ' ')} statement title "
                                    "(nor does an adjacent page with the same columns)")
                    continue
            page_basis = detect_basis(title_text)
            if self.expected_basis == "consolidated" and page_basis != "consolidated":
                return self._fail(loc, f"report basis is consolidated but page {loc.page} is "
                                       f"{page_basis or 'not labelled consolidated'}", rejected=True)
            if self.expected_basis in {"unconsolidated", "separate"} and page_basis == "consolidated":
                return self._fail(loc, f"report basis is {self.expected_basis} but page {loc.page} "
                                       "is a consolidated statement", rejected=True)
            unit, unit_note = detect_unit(text)
            if unit is None:
                failures.append(f"page {loc.page}: {unit_note}")
                continue
            year = str(_fy(loc.period))
            read = read_line_item(text, loc.label or "", year)
            if not read.ok:
                failures.append(read.reason)
                continue
            value = read.value * SCALES[unit]
            title = next((ln.strip() for ln in title_text.splitlines()
                          if any(k in ln.lower() for k in keywords)), None)
            if title_page != int(loc.page):
                title = f"{title} (title on p.{title_page}; two-page statement)"
            how = f"read from column {year} ({unit_note})"
            if read.reason != "located":
                how += f"; {read.reason}"
            return FactRead(True, loc.metric, loc.period, how,
                            value_pkr=value, unit=unit, scale=SCALES[unit], pdf_path=relpath,
                            pdf_page=int(loc.page), statement=title, page_basis=page_basis,
                            line=read.line, value_text=read.value_text, extraction_mode=mode,
                            value_basis=loc.value_basis, stage_b_value=loc.stage_b_value,
                            pdf_sha256=self.source.sha256(relpath))
        return self._fail(loc, failures[0] if failures else "figure not located")

    def _read_derived(self, cleaned: dict[str, Any], loc: Locator) -> FactRead:
        reads = []
        for comp in loc.derived["components"]:
            sub = locate_fact(cleaned, comp, loc.period, value_basis=None,
                              cur_year=loc.doc_year)
            if sub.problem and loc.value_basis != "original" and loc.pdf_path and loc.page:
                # Component with no stored fact (e.g. SYS NonCurrentLiabilities): locate its
                # section subtotal on the parent's page by heading. Never uses a stored value.
                words = re.sub(r"(?<!^)(?=[A-Z])", " ", comp).lower()
                sub = Locator(comp, loc.period, loc.pdf_path, loc.page, f"Total {words}",
                              loc.doc_year, loc.value_basis)
            sub.value_basis, sub.doc_year = loc.value_basis, loc.doc_year
            reads.append(self.read(cleaned, sub))
        comps = [r.to_dict() for r in reads]
        bad = [r for r in reads if not r.ok]
        if bad:
            return self._fail(loc, f"derived as {loc.derived['formula']}; input "
                                   f"{bad[0].metric} not read from PDF: {bad[0].reason}",
                              components=comps, derived_op=loc.derived["op"])
        if loc.derived["op"] == "subtract" and len(reads) == 2:
            value = reads[0].value_pkr - reads[1].value_pkr
        else:
            value = sum(r.value_pkr for r in reads)
        return FactRead(True, loc.metric, loc.period,
                        f"derived from PDF-read inputs as {loc.derived['formula']}",
                        value_pkr=value, unit=reads[0].unit, scale=max(r.scale for r in reads),
                        pdf_path=reads[0].pdf_path, pdf_page=reads[0].pdf_page,
                        statement=reads[0].statement, value_basis=loc.value_basis,
                        stage_b_value=loc.stage_b_value, components=comps,
                        pdf_sha256=reads[0].pdf_sha256, derived_op=loc.derived["op"])


# --------------------------------------------------------------------------- claim checks
def _evidence_identity(evidence_id: str | None) -> tuple[str | None, str | None]:
    if not evidence_id:
        return None, None
    m = re.match(r"^([A-Z0-9]+)-(?:REF-)?(FY\d{4})-", evidence_id)
    return (m.group(1), m.group(2)) if m else (None, None)


def _result(claim: dict[str, Any], outcome: str, explanation: str, *, ctx, method: str,
            pdf_value: float | None = None, reads: list[FactRead] | None = None,
            extraction_error: bool = False, mixed_value: float | None = None,
            independence: str | None = None, input_sources: list[dict[str, Any]] | None = None,
            input_contradicted: bool = False) -> dict[str, Any]:
    reads = reads or []
    if input_sources is None:
        input_sources = [_input_record(r) for r in reads]
    if independence is None:
        independence = INDEPENDENT_PDF if outcome in {STATUS_SUPPORTED, STATUS_CONTRADICTED}             else UNVERIFIABLE
    basis = ("mixed" if independence == MIXED else
             "pdf_only" if independence == INDEPENDENT_PDF else "none")
    primary = next((r for r in reads if r.ok), reads[0] if reads else None)
    return {
        "claim_id": claim.get("claim_id"),
        "ticker": ctx.ticker,
        "financial_year": claim.get("period"),
        "metric": claim.get("metric_key") or claim.get("metric"),
        "claimed_value": claim.get("claimed_value"),
        "unit": claim.get("unit"),
        "pdf_value": pdf_value,
        "mixed_value": mixed_value,
        "evidence_basis": basis,
        "pdf_value_pkr": primary.value_pkr if primary and method == "pdf_line_item" else None,
        "page_unit": primary.unit if primary else None,
        "page_scale": primary.scale if primary else None,
        "pdf_path": primary.pdf_path if primary else None,
        "pdf_filename": PurePosixPath(primary.pdf_path).name if primary and primary.pdf_path else None,
        "pdf_page": primary.pdf_page if primary else None,
        "statement": primary.statement if primary else None,
        "evidence_id": claim.get("evidence_id"),
        "value_basis": primary.value_basis if primary else None,
        "outcome": outcome,
        "method": method,
        "independence": independence,
        "explanation": explanation,
        "extraction_error_detected": extraction_error,
        "input_contradicted": input_contradicted,
        "input_sources": input_sources,
        "inputs": [r.to_dict() for r in reads],
    }


def _stage_b_disagrees(read: FactRead) -> bool:
    if not read.ok or read.stage_b_value is None or read.value_pkr is None:
        return False
    tol = max(1.0, (read.scale or 1.0) / 2.0 + 1.0)
    a, b = float(read.stage_b_value), float(read.value_pkr)
    if read.metric == "CostOfRevenue":
        a, b = abs(a), abs(b)
    return abs(a - b) > tol


def _scale_only_difference(read: FactRead) -> bool:
    """PDF and Stage B agree up to a factor of 1e3 / 1e6: a page-unit ambiguity, not an error."""
    if not read.ok or not read.stage_b_value or not read.value_pkr:
        return False
    ratio = abs(float(read.stage_b_value) / float(read.value_pkr))
    return any(abs(ratio - f) <= 1e-4 * f for f in (1e3, 1e6, 1e-3, 1e-6))


def _unit_ambiguous_result(claim: dict[str, Any], reads: list[FactRead], *, ctx) -> dict[str, Any]:
    odd = [r for r in reads if _scale_only_difference(r)]
    detail = "; ".join(f"{r.period} {r.metric}: PDF {r.value_text} (page unit {r.unit}) vs Stage B "
                       f"{r.stage_b_value:,.0f} PKR" for r in odd)
    return _result(claim, STATUS_UNVERIFIABLE,
                   f"PDF input matches Stage B only at a different scale ({detail}): page unit "
                   "ambiguous, so the ratio is not recomputed", ctx=ctx, method="pdf_ratio_recompute",
                   reads=reads)


def _compare(claimed: float, expected: float, tol: float) -> str:
    return STATUS_SUPPORTED if abs(claimed - expected) <= tol else STATUS_CONTRADICTED


def _other_scale_matches(claimed: float, expected: float, tol: float) -> bool:
    return any(abs(claimed - expected * f) <= tol for f in (1e3, 1e6, 1e-3, 1e-6))


def _ratio_value(metric: str, a: float, b: float) -> float:
    if metric in GROWTH_INPUT:
        return (a - b) / abs(b) * 100.0
    return a / b * (100.0 if metric in PERCENT_RATIOS else 1.0)


_SCALE_FACTORS = (1e3, 1e6, 1e-3, 1e-6)


def _dict_disagrees(d: dict[str, Any]) -> bool:
    """A PDF read (as a dict) that disproves its Stage B value; a pure scale difference is a
    page-unit ambiguity, not a disproof."""
    if not d.get("ok") or d.get("stage_b_value") is None or d.get("value_pkr") is None:
        return False
    a, b = float(d["stage_b_value"]), float(d["value_pkr"])
    if d.get("metric") == "CostOfRevenue":
        a, b = abs(a), abs(b)
    if abs(a - b) <= max(1.0, (d.get("scale") or 1.0) / 2.0 + 1.0):
        return False
    q = abs(a / b) if b else 0.0
    return not any(abs(q - f) <= 1e-4 * f for f in _SCALE_FACTORS)


def _input_record(read: FactRead | dict[str, Any], *, used: float | None = None,
                  source: str | None = None, status: str | None = None,
                  note: str | None = None) -> dict[str, Any]:
    """Provenance of one calculation input: where the value used came from and how it was checked.

    source: 'pdf' (read from the original PDF), 'stage_b' (Stage B value, not read from the PDF),
    'mixed' (derived input rebuilt from PDF-read and Stage B components) or 'not_read'.
    """
    d = read.to_dict() if isinstance(read, FactRead) else read
    if source is None:
        if d.get("ok"):
            source, used = "pdf", d.get("value_pkr")
            sb, pv = d.get("stage_b_value"), d.get("value_pkr")
            scale_only = bool(sb and pv) and any(
                abs(abs(sb / pv) - f) <= 1e-4 * f for f in _SCALE_FACTORS)
            status = ("pdf_unit_ambiguous_vs_stage_b" if scale_only else
                      "pdf_contradicts_stage_b" if _dict_disagrees(d) else
                      "pdf_matches_stage_b" if sb is not None else "pdf_read")
        else:
            source, status = "not_read", "not_read_from_pdf"
    rec = {"metric": d.get("metric"), "period": d.get("period"), "source": source,
           "status": status, "value_used_pkr": used,
           "pdf_value_pkr": d.get("value_pkr") if d.get("ok") else None,
           "stage_b_value_pkr": d.get("stage_b_value"), "pdf_page": d.get("pdf_page"),
           "line": d.get("line"), "reason": d.get("reason")}
    if d.get("components"):
        rec["components"] = [_input_record(c) for c in d["components"]]
    if note:
        rec["note"] = note
    return rec


def _fallback_input(read: FactRead) -> dict[str, Any]:
    """Value used for an input the PDF could not supply.

    A derived input (e.g. TotalLiabilities = TotalAssets - TotalEquity) is rebuilt from its
    components, using every component that WAS read from the PDF, so a Stage B component the PDF
    disproves never leaks into the fallback. Otherwise the Stage B value is used.
    """
    comps = read.components or []
    if comps and any(c.get("ok") for c in comps):
        vals = [c.get("value_pkr") if c.get("ok") else c.get("stage_b_value") for c in comps]
        if None not in vals:
            value = (vals[0] - vals[1] if read.derived_op == "subtract" and len(vals) == 2
                     else sum(vals))
            parts = ", ".join(f"{c.get('metric')} from {'PDF' if c.get('ok') else 'Stage B'}"
                              for c in comps)
            return _input_record(read, used=value, source="mixed",
                                 status="rebuilt_from_pdf_and_stage_b_components",
                                 note=f"derived input rebuilt with {parts}")
    return _input_record(read, used=read.stage_b_value, source="stage_b",
                         status="stage_b_used_not_read_from_pdf")


def _partial_input_result(claim: dict[str, Any], metric: str, reads: list[FactRead],
                          bad: list[FactRead], formula: str, tol: float, *, ctx) -> dict[str, Any]:
    """Ratio/growth claim where only some inputs could be read from the PDF.

    The PDF alone cannot confirm the claim, so it is never Supported here. When an input that WAS
    read from the PDF (or a component of one) disproves the Stage B figure behind the claim, the
    claim is re-evaluated with every PDF figure available and Stage B only for what the PDF could
    not supply (``mixed_value``, never ``pdf_value``):
      * still fails -> Contradicted, independence ``mixed_evidence`` (not independent PDF);
      * still within tolerance -> Unverifiable with ``input_contradicted``: an essential input is
        wrong, so a Stage B fallback must not mark the claim Supported.
    """
    claimed = float(claim.get("claimed_value"))
    unit = claim.get("unit") or ""
    reason = (f"ratio inputs not all read from PDF: {bad[0].period} {bad[0].metric}: "
              f"{bad[0].reason}")
    leaves = [r.to_dict() for r in reads] + [c for r in reads for c in (r.components or [])]
    disproved = [d for d in leaves if _dict_disagrees(d)]
    if not disproved:
        return _result(claim, STATUS_UNVERIFIABLE, reason, ctx=ctx,
                       method="pdf_ratio_recompute", reads=reads)
    records = [_input_record(r) if r.ok else _fallback_input(r) for r in reads]
    values = [rec["value_used_pkr"] for rec in records]
    unique = {(d["metric"], d["period"]): d for d in disproved}.values()
    detail = "; ".join(f"{d['period']} {d['metric']}: Stage B {d['stage_b_value']:,.0f} vs PDF "
                       f"{d['value_pkr']:,.0f} PKR" for d in unique)
    if any(v is None for v in values) or values[1] == 0:
        return _result(claim, STATUS_UNVERIFIABLE,
                       f"{reason}. The PDF disproves an input ({detail}); the claim could not be "
                       "re-evaluated without the unread input, so it is not confirmed",
                       ctx=ctx, method="pdf_partial_recompute", reads=reads,
                       input_sources=records, input_contradicted=True)
    value = _ratio_value(metric, float(values[0]), float(values[1]))
    origin = {"pdf": "PDF", "stage_b": "Stage B (not read from PDF)",
              "mixed": "PDF + Stage B components"}
    used = ", ".join(f"{rec['period']} {rec['metric']} {rec['value_used_pkr']:,.0f} from "
                     f"{origin[rec['source']]}" for rec in records)
    expl = (f"{reason}. The PDF disproves an input the claim was built on ({detail}). Mixed-evidence "
            f"recompute {metric} = {formula} = {value:.4f} using {used}; claim {claimed} {unit}; "
            f"tolerance ±{tol:.4g}")
    if _compare(claimed, value, tol) == STATUS_CONTRADICTED:
        return _result(claim, STATUS_CONTRADICTED, expl, ctx=ctx, method="pdf_partial_recompute",
                       reads=reads, extraction_error=True, mixed_value=value, independence=MIXED,
                       input_sources=records)
    return _result(claim, STATUS_UNVERIFIABLE,
                   expl + ": within tolerance, but an essential input is contradicted by the PDF "
                          "and another was not read, so the claim is not confirmed",
                   ctx=ctx, method="pdf_partial_recompute", reads=reads, mixed_value=value,
                   input_sources=records, input_contradicted=True)


def verify_claim_against_pdf(claim: dict[str, Any], cleaned: dict[str, Any],
                             reader: PdfFactReader, ctx) -> dict[str, Any]:
    metric = normalize_metric_key(claim)
    claimed = claim.get("claimed_value")
    period = claim.get("period")
    unit = claim.get("unit") or ""
    if claimed is None or not period or not metric:
        return _result(claim, STATUS_UNVERIFIABLE, "claim has no numeric value, period or metric",
                       ctx=ctx, method="none")
    eid_ticker, eid_period = _evidence_identity(claim.get("evidence_id"))
    if eid_ticker and eid_ticker != ctx.ticker:
        return _result(claim, STATUS_UNVERIFIABLE,
                       f"evidence ID {claim.get('evidence_id')} belongs to {eid_ticker}, not "
                       f"{ctx.ticker}: evidence rejected", ctx=ctx, method="none")
    if eid_period and eid_period != period:
        return _result(claim, STATUS_UNVERIFIABLE,
                       f"claim period {period} does not match its evidence ID period {eid_period}: "
                       "no PDF figure is compared for a mismatched citation", ctx=ctx, method="none")
    cur_year = _fy(ctx.cur)
    value_basis = claim.get("value_basis")
    display = (claim.get("span_in_sentence") or {}).get("text") if isinstance(
        claim.get("span_in_sentence"), dict) else None
    tol = tolerance_for_claim(float(claimed), unit, display_hint=display)

    if metric in SOURCE_FACT_KEYS or metric in {"OperatingProfit", "TotalAssets"}:
        read = reader.read(cleaned, locate_fact(cleaned, metric, period, value_basis=value_basis,
                                                cur_year=cur_year))
        if not read.ok:
            return _result(claim, STATUS_UNVERIFIABLE, f"PDF figure not established: {read.reason}",
                           ctx=ctx, method="pdf_line_item", reads=[read])
        claimed_pkr, kind = claim_to_canonical(float(claimed), unit)
        if kind != "PKR":
            return _result(claim, STATUS_UNVERIFIABLE, f"claim unit '{unit}' is not a money unit",
                           ctx=ctx, method="pdf_line_item", reads=[read])
        pdf_pkr = read.value_pkr
        if metric == "CostOfRevenue":
            pdf_pkr = abs(pdf_pkr)
        expected = expected_to_claim_unit(pdf_pkr, unit, "PKR")
        tol_c = tol + expected_to_claim_unit((read.scale or 1.0) / 2.0, unit, "PKR")
        if float(claimed) * expected < 0 and abs(abs(float(claimed)) - abs(expected)) <= tol_c:
            return _result(claim, STATUS_UNVERIFIABLE,
                           f"PDF prints {read.value_text} (sign differs from the claim): sign "
                           "convention ambiguous", ctx=ctx, method="pdf_line_item",
                           pdf_value=expected, reads=[read])
        outcome = _compare(float(claimed), expected, tol_c)
        if outcome == STATUS_CONTRADICTED and _other_scale_matches(float(claimed), expected, tol_c):
            return _result(claim, STATUS_UNVERIFIABLE,
                           f"claim matches the PDF figure only at a different scale (PDF "
                           f"{read.value_text}, page unit {read.unit}): unit ambiguous",
                           ctx=ctx, method="pdf_line_item", pdf_value=expected, reads=[read])
        stage_b_wrong = _stage_b_disagrees(read)
        expl = (f"PDF p.{read.pdf_page} line '{read.line}' gives {read.value_text} "
                f"({read.unit}) = {expected:,.4f} {unit}; claim {claimed} {unit}; tolerance ±{tol_c:.4g}")
        if stage_b_wrong:
            expl += (f". Extraction disagreement: Stage B/curated value {read.stage_b_value:,.0f} "
                     f"PKR vs PDF {read.value_pkr:,.0f} PKR")
        return _result(claim, outcome, expl, ctx=ctx, method="pdf_line_item", pdf_value=expected,
                       reads=[read], extraction_error=stage_b_wrong and outcome == STATUS_CONTRADICTED)

    if metric in RATIO_INPUTS or metric in GROWTH_INPUT:
        if metric in GROWTH_INPUT:
            prior = claim.get("comparison_period") or ctx.prev
            if not prior:
                return _result(claim, STATUS_UNVERIFIABLE, "growth claim without a comparison period",
                               ctx=ctx, method="pdf_ratio_recompute")
            base = GROWTH_INPUT[metric]
            locs = [locate_fact(cleaned, base, period, value_basis=None, cur_year=cur_year),
                    locate_fact(cleaned, base, prior, value_basis=None, cur_year=cur_year)]
        else:
            locs = [locate_fact(cleaned, m, period, value_basis=value_basis, cur_year=cur_year)
                    for m in RATIO_INPUTS[metric]]
        reads = [reader.read(cleaned, loc) for loc in locs]
        if metric in GROWTH_INPUT:
            formula = f"({reads[0].period} - {reads[1].period}) / |{reads[1].period}| x 100"
        else:
            formula = f"{RATIO_INPUTS[metric][0]} / {RATIO_INPUTS[metric][1]}" + (
                " x 100" if metric in PERCENT_RATIOS else "")
        if any(_scale_only_difference(r) for r in reads):
            return _unit_ambiguous_result(claim, reads, ctx=ctx)
        bad = [r for r in reads if not r.ok]
        if bad:
            return _partial_input_result(claim, metric, reads, bad, formula, tol, ctx=ctx)
        a, b = reads[0].value_pkr, reads[1].value_pkr
        if b == 0:
            return _result(claim, STATUS_UNVERIFIABLE, "denominator read from PDF is zero",
                           ctx=ctx, method="pdf_ratio_recompute", reads=reads)
        value = _ratio_value(metric, a, b)
        outcome = _compare(float(claimed), value, tol)
        input_errors = [r for r in reads if _stage_b_disagrees(r)]
        expl = (f"recomputed {metric} = {formula} from PDF-read inputs = {value:.4f}; "
                f"claim {claimed} {unit}; tolerance ±{tol:.4g}")
        if input_errors:
            expl += "; extraction disagreement in " + ", ".join(
                f"{r.period} {r.metric} (Stage B {r.stage_b_value:,.0f} vs PDF {r.value_pkr:,.0f})"
                for r in input_errors)
        return _result(claim, outcome, expl, ctx=ctx, method="pdf_ratio_recompute",
                       pdf_value=value, reads=reads,
                       extraction_error=bool(input_errors) and outcome == STATUS_CONTRADICTED)

    return _result(claim, STATUS_UNVERIFIABLE, f"metric {metric} has no PDF verification rule",
                   ctx=ctx, method="none")


def verify_claims_against_pdf(claims_doc: dict[str, Any], cleaned: dict[str, Any], *,
                              source: PdfPageSource | None = None,
                              live: bool = False) -> dict[str, Any]:
    """Independent PDF verification of every numeric claim for the active RunContext."""
    ctx = get_context()
    entity = cleaned.get("entity") or ctx.ticker
    if str(entity).upper() != ctx.ticker:
        raise ValueError(f"cleaned evidence belongs to {entity}, run context is {ctx.ticker}")
    reader = PdfFactReader(source or default_source(), ticker=ctx.ticker,
                           name=cleaned.get("name") or ctx.name,
                           expected_basis=cleaned.get("basis") or ctx.basis)
    results = [verify_claim_against_pdf(c, cleaned, reader, ctx)
               for c in claims_doc.get("claims") or [] if c.get("claimed_value") is not None]
    summary = {
        "total_claims": len(results),
        "supported": sum(r["outcome"] == STATUS_SUPPORTED for r in results),
        "contradicted": sum(r["outcome"] == STATUS_CONTRADICTED for r in results),
        "unverifiable": sum(r["outcome"] == STATUS_UNVERIFIABLE for r in results),
        "contradicted_independent_pdf": sum(r["outcome"] == STATUS_CONTRADICTED
                                            and r["independence"] == INDEPENDENT_PDF for r in results),
        "contradicted_mixed_evidence": sum(r["outcome"] == STATUS_CONTRADICTED
                                           and r["independence"] == MIXED for r in results),
        "input_contradicted_unconfirmed": sum(r["outcome"] == STATUS_UNVERIFIABLE
                                              and bool(r.get("input_contradicted")) for r in results),
        "extraction_errors_detected": sum(bool(r["extraction_error_detected"]) for r in results),
        "evidence_rejected": sum(any(i.get("rejected_evidence") for i in r["inputs"]) for r in results),
    }
    pdfs = sorted({i.get("pdf_path") for r in results for i in r["inputs"] if i.get("pdf_path")})
    return {
        "entity": ctx.ticker,
        "period": ctx.cur,
        "method": METHOD_VERSION,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "check_mode": "live" if live else "pipeline_run",
        "description": (
            "Each numeric claim is compared with the figure read from the original annual-report "
            "PDF page (pypdf text), using Stage B / curated facts only to locate the PDF, page and "
            "line label. Ratios are recomputed from PDF-read inputs. When the PDF disproves an "
            "input but cannot supply another, the claim is re-evaluated with mixed evidence "
            "(mixed_value, independence 'mixed_evidence'), never counted as independent PDF "
            "evidence and never Supported. No LLM."
        ),
        "pdfs": [{"path": p, "sha256": reader.source.sha256(p)} for p in pdfs],
        "summary": summary,
        "results": results,
    }


# --------------------------------------------------------------------------- merge + scoring
def apply_pdf_verification(document: dict[str, Any], pdf_doc: dict[str, Any]) -> dict[str, Any]:
    """Merge PDF results into a reference-store verification document (in place, returned).

    Final status: Contradicted if either check contradicts; Supported if the PDF confirms;
    Unverifiable if the PDF disproves an essential input (``input_contradicted``), so a Stage B
    agreement can never make such a claim Supported; otherwise the reference-store status.
    ``verification_mode`` becomes the independence class (independent_pdf, mixed_evidence,
    limited_independence or unverifiable); the reference-store mode is kept as
    ``reference_store_mode``.
    """
    by_claim = {r["claim_id"]: r for r in pdf_doc.get("results") or []}
    for row in document.get("results") or []:
        pdf = by_claim.get(row.get("claim_id"))
        if pdf is None:
            continue
        prior_status = row.get("status")
        row["reference_store_status"] = prior_status
        row["reference_store_mode"] = row.get("verification_mode")
        row["pdf_verification"] = pdf
        outcome = pdf["outcome"]
        if outcome == STATUS_CONTRADICTED or prior_status == STATUS_CONTRADICTED:
            row["status"] = STATUS_CONTRADICTED
        elif outcome == STATUS_SUPPORTED:
            row["status"] = STATUS_SUPPORTED
        elif pdf.get("input_contradicted"):
            row["status"] = STATUS_UNVERIFIABLE
        if pdf.get("independence") == MIXED and outcome == STATUS_CONTRADICTED:
            independence = MIXED
        elif outcome in {STATUS_SUPPORTED, STATUS_CONTRADICTED}:
            independence = INDEPENDENT_PDF
        elif row["status"] == STATUS_SUPPORTED:
            independence = LIMITED
        else:
            independence = UNVERIFIABLE
        row["independence"] = independence
        row["verification_mode"] = independence
        prefix = {STATUS_SUPPORTED: "Original PDF confirms the claim",
                  STATUS_CONTRADICTED: "Original PDF contradicts the claim",
                  STATUS_UNVERIFIABLE: "Original PDF check inconclusive"}[outcome]
        if independence == MIXED:
            prefix = ("Contradicted using mixed evidence (a PDF figure disproves a Stage B input; "
                      "another input is not read from the PDF)")
        elif pdf.get("input_contradicted") and row["status"] == STATUS_UNVERIFIABLE:
            prefix = ("Not confirmed: the original PDF disproves an essential input, so the Stage B "
                      "agreement does not count as support")
        row["reason"] = f"{prefix}: {pdf['explanation']} | Reference store: {row.get('reason') or '—'}"
    results = document.get("results") or []
    summary = dict(document.get("summary") or {})
    summary.update({
        "total_claims": len(results),
        "supported": sum(r.get("status") == STATUS_SUPPORTED for r in results),
        "contradicted": sum(r.get("status") == STATUS_CONTRADICTED for r in results),
        "unverifiable": sum(r.get("status") == STATUS_UNVERIFIABLE for r in results),
    })
    summary.update(independence_counts(results))
    summary["extraction_errors_detected"] = (pdf_doc.get("summary") or {}).get("extraction_errors_detected", 0)
    document["summary"] = summary
    document["pdf_verification"] = {k: pdf_doc.get(k) for k in
                                    ("method", "checked_at", "check_mode", "description", "pdfs", "summary")}
    return document


def independence_counts(results: list[dict[str, Any]]) -> dict[str, int]:
    out = {"independent_pdf_supported": 0, "independent_pdf_contradicted": 0,
           "mixed_evidence_contradicted": 0, "limited_independence_supported": 0,
           "unverifiable_claims": 0, "input_contradicted_unverifiable": 0}
    for r in results:
        ind = r.get("independence")
        if r.get("status") == STATUS_UNVERIFIABLE and (r.get("pdf_verification") or {}).get(
                "input_contradicted"):
            out["input_contradicted_unverifiable"] += 1
        if ind == INDEPENDENT_PDF and r.get("status") == STATUS_SUPPORTED:
            out["independent_pdf_supported"] += 1
        elif ind == INDEPENDENT_PDF and r.get("status") == STATUS_CONTRADICTED:
            out["independent_pdf_contradicted"] += 1
        elif ind == MIXED and r.get("status") == STATUS_CONTRADICTED:
            out["mixed_evidence_contradicted"] += 1
        elif r.get("status") == STATUS_SUPPORTED:
            out["limited_independence_supported"] += 1
        elif r.get("status") == STATUS_UNVERIFIABLE:
            out["unverifiable_claims"] += 1
    return out


def save_pdf_verification(pdf_doc: dict[str, Any], path: Path | None = None) -> Path:
    import json

    out = path or get_context().pdf_verification_path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pdf_doc, indent=2) + "\n", encoding="utf-8")
    return out
