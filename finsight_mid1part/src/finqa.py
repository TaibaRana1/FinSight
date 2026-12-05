"""Load FinQA tables (dataset/*.json) and convert usable line items into SEC-like company-facts.

FinQA is a financial QA dataset (tables + questions), not complete statements.
For Mid-1 it can supply real multi-year Revenue / CostOfRevenue / GrossProfit for
companies like AAPL — enough for RevenueGrowth and GrossMargin — but usually not
Debt-to-Equity or Current Ratio. Full five-metric demos still use sample/SEC.
"""
from __future__ import annotations

import json
import pathlib
import re
from collections import defaultdict
ROOT = pathlib.Path(__file__).resolve().parent.parent
PROJECT = ROOT.parent
FINQA_DIR = PROJECT / "dataset"
RAW_FINQA = ROOT / "data" / "raw" / "finqa"

# FinQA row label -> us-gaap tag used by clean.parse_companyfacts
LINE_MAP = [
    (re.compile(r"^(net sales|total net sales|net revenue|sales and service revenues)$", re.I),
     "RevenueFromContractWithCustomerExcludingAssessedTax"),
    (re.compile(r"^(cost of sales|cost of revenue|cost of goods( and services)? sold)$", re.I),
     "CostOfGoodsAndServicesSold"),
    (re.compile(r"^(gross (margin|profit))$", re.I),
     "GrossProfit"),
    (re.compile(r"^(net income|net earnings|net profit)( \(loss\))?$", re.I),
     "NetIncomeLoss"),
    (re.compile(r"^total assets$", re.I),
     "Assets"),
    (re.compile(r"^total liabilities$", re.I),
     "Liabilities"),
    (re.compile(r"^(total )?(stockholders|shareholders)[’']? equity$", re.I),
     "StockholdersEquity"),
    (re.compile(r"^(total )?current assets$", re.I),
     "AssetsCurrent"),
    (re.compile(r"^(total )?current liabilities$", re.I),
     "LiabilitiesCurrent"),
]

NUM_RE = re.compile(
    r"(?<![\w.])(?P<neg>-)?\$?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<paren>\(\s*\d[\d,]*(?:\.\d+)?\s*\))?",
    re.I,
)


def dataset_files() -> list[pathlib.Path]:
    if not FINQA_DIR.is_dir():
        return []
    return sorted(p for p in FINQA_DIR.glob("*.json") if p.name != "private_test.json")


def _ticker(filename: str) -> str | None:
    if not filename or "/" not in filename:
        return None
    return filename.split("/", 1)[0].upper()


def _parse_number(cell) -> float | None:
    s = str(cell).strip()
    if not s or s in {".", "-", "—", "n/a", "na"}:
        return None
    m = NUM_RE.search(s.replace(" ", ""))
    if not m:
        m = NUM_RE.search(s)
    if not m:
        return None
    val = float(m.group("num").replace(",", ""))
    if m.group("neg") or m.group("paren") or s.strip().startswith("("):
        val = -abs(val)
    # FinQA money cells are already in millions for Apple income statements
    return val * 1_000_000


def _year_from_header(cell) -> int | None:
    m = re.search(r"(20\d{2})", str(cell))
    return int(m.group(1)) if m else None


def _extract_item(item: dict) -> list[tuple[str, int, float]]:
    table = item.get("table") or []
    if len(table) < 2:
        return []
    header = table[0]
    year_cols: list[tuple[int, int]] = []
    for idx, cell in enumerate(header):
        if idx == 0:
            continue
        year = _year_from_header(cell)
        if year:
            year_cols.append((idx, year))
    if len(year_cols) < 2:
        return []

    out: list[tuple[str, int, float]] = []
    for row in table[1:]:
        if not row:
            continue
        label = str(row[0]).strip()
        tag = next((t for rx, t in LINE_MAP if rx.search(label)), None)
        if not tag:
            continue
        for col, year in year_cols:
            if col >= len(row):
                continue
            val = _parse_number(row[col])
            if val is None:
                continue
            out.append((tag, year, val))
    return out


def _fy_window(year: int) -> tuple[str, str]:
    # Apple-style late-September fiscal year end (good enough for Mid-1 period labels)
    end = f"{year}-09-28"
    start = f"{year - 1}-09-25"
    return start, end


def build_companyfacts(ticker: str, refresh: bool = False) -> dict:
    """Aggregate FinQA tables for one ticker into SEC company-facts JSON and archive raw + converted."""
    ticker = ticker.upper()
    cache = RAW_FINQA / f"{ticker}_companyfacts.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))

    files = dataset_files()
    if not files:
        raise FileNotFoundError(
            f"No FinQA JSON found in {FINQA_DIR}. Expected train.json / dev.json / test.json."
        )

    # Prefer richest tables: keep latest filing per (tag, year), preferring higher year sets
    best: dict[tuple[str, int], tuple[float, str]] = {}
    sources: list[dict] = []
    for path in files:
        for item in json.loads(path.read_text(encoding="utf-8")):
            if _ticker(item.get("filename", "")) != ticker:
                continue
            extracted = _extract_item(item)
            if not extracted:
                continue
            sources.append({
                "id": item.get("id"),
                "filename": item.get("filename"),
                "split": path.name,
                "qa": item.get("qa", {}).get("question"),
                "rows": len(item.get("table") or []),
            })
            for tag, year, val in extracted:
                key = (tag, year)
                # Prefer values from the filing whose filename year matches the column year
                file_year = _year_from_header(item.get("filename", ""))
                score = 2 if file_year == year else 1
                prev = best.get(key)
                if prev is None or score >= prev[0]:
                    best[key] = (score, val, item.get("id", path.name))

    if not best:
        raise FileNotFoundError(f"No usable FinQA financial tables for {ticker}.")

    units: dict[str, list] = defaultdict(list)
    for (tag, year), (_score, val, src_id) in sorted(best.items()):
        start, end = _fy_window(year)
        units[tag].append({
            "start": start,
            "end": end,
            "val": val,
            "form": "10-K",
            "filed": f"{year}-11-01",
            "fp": "FY",
            "frame": f"CY{year}",
            "finqa_source": src_id,
        })

    payload = {
        "cik": 0,
        "entityName": f"{ticker} (FinQA-derived)",
        "facts": {"us-gaap": {tag: {"units": {"USD": entries}} for tag, entries in units.items()}},
        "_meta": {
            "source": "FinQA",
            "dataset_dir": str(FINQA_DIR),
            "ticker": ticker,
            "examples_used": sources[:40],
            "note": (
                "Converted from FinQA report tables. Usually covers income-statement lines "
                "(revenue/cost/gross profit); balance-sheet ratios may be unavailable."
            ),
        },
    }

    RAW_FINQA.mkdir(parents=True, exist_ok=True)
    # archive a compact raw index of which FinQA examples were used
    (RAW_FINQA / f"{ticker}_finqa_index.json").write_text(
        json.dumps(sources, indent=2), encoding="utf-8"
    )
    cache.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def list_finqa_companies(refresh: bool = False) -> list[str]:
    """Tickers with net-sales style FinQA tables. Cached so Streamlit startup stays fast."""
    cache = RAW_FINQA / "companies.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))

    tickers: set[str] = set()
    sales_rx = re.compile(r"net sales|net revenue|sales and service revenues", re.I)
    for path in dataset_files():
        for item in json.loads(path.read_text(encoding="utf-8")):
            t = _ticker(item.get("filename", ""))
            if not t:
                continue
            labels = " ".join(str(r[0]) for r in (item.get("table") or [])[1:8])
            if sales_rx.search(labels):
                tickers.add(t)
    companies = sorted(tickers)
    RAW_FINQA.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(companies, indent=2), encoding="utf-8")
    return companies
