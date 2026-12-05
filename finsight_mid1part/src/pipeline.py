"""Glue: raw -> clean -> aligned -> validated -> indexed (with metrics)."""
from __future__ import annotations
from . import ingest, clean, align, metrics
from .store import EvidenceStore


def build_store(ticker: str, source: str = "sample", refresh: bool = False, save: bool = True):
    ticker = ticker.upper()
    raw = ingest.load_raw(ticker, source, refresh)
    source_label = {
        "sample": "Sample fixture",
        "sec": "SEC EDGAR",
        "finqa": "FinQA dataset",
    }.get(source.lower(), source)
    facts = align.align(clean.parse_companyfacts(raw, ticker, source=source_label))
    check = align.assert_valid(facts)            # raises on bad data
    store = EvidenceStore(facts)
    for period in store.periods(ticker, "Revenue"):
        store.add(*metrics.compute_all(store, ticker, period))
    if save:
        store.save(ingest.ROOT / "data" / "clean" / f"{ticker}.json")
    return store, check
