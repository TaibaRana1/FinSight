"""Step 1: get raw data for ONE company and save it untouched in data/raw/."""
from __future__ import annotations
import json, os, pathlib
import requests
from . import finqa

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SAMPLE = ROOT / "data" / "sample"

# Pilot companies -> SEC CIK. Add more only after the first one works end to end.
CIKS = {"AAPL": "0000320193", "MSFT": "0000789019", "GOOGL": "0001652044"}


def fetch_sec(ticker: str, refresh: bool = False) -> dict:
    """SEC EDGAR company-facts JSON. Cached to disk so demo day never depends on the network.
    SEC requires a descriptive User-Agent: set SEC_USER_AGENT="Your Name your@email"."""
    ticker = ticker.upper()
    cache = RAW / f"{ticker}_companyfacts.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text())
    ua = os.getenv("SEC_USER_AGENT")
    if not ua:
        raise RuntimeError('Set SEC_USER_AGENT="Your Name your@email" (SEC requires it).')
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIKS[ticker]}.json"
    r = requests.get(url, headers={"User-Agent": ua}, timeout=30)
    r.raise_for_status()
    RAW.mkdir(parents=True, exist_ok=True)
    cache.write_text(r.text)           # raw, untouched
    return r.json()


def load_sample(ticker: str) -> dict:
    p = SAMPLE / f"{ticker.upper()}_companyfacts.json"
    if not p.exists():
        raise FileNotFoundError(f"No sample file for {ticker}; use source='sec'.")
    raw_text = p.read_text()
    cache = RAW / "sample" / f"{ticker.upper()}_companyfacts.json"
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(raw_text)
    return json.loads(raw_text)


def load_finqa(ticker: str, refresh: bool = False) -> dict:
    """Build company-facts from the FinQA dataset folder (../dataset) and archive under data/raw/finqa/."""
    return finqa.build_companyfacts(ticker, refresh=refresh)


def load_raw(ticker: str, source: str = "sample", refresh: bool = False) -> dict:
    source = source.lower()
    if source == "sample":
        return load_sample(ticker)
    if source == "finqa":
        return load_finqa(ticker, refresh)
    if source == "sec":
        return fetch_sec(ticker, refresh)
    raise ValueError(f"Unsupported data source: {source}")
