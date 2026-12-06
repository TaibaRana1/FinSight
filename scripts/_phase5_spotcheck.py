"""Phase 5 spot-checks against known published figures."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OBS = ROOT / "data" / "processed" / "financial_observations_all.csv"


def load() -> list[dict[str, str]]:
    with OBS.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find(
    rows: list[dict[str, str]],
    ticker: str,
    year: int,
    item: str,
    basis: str | None = None,
    comparative: bool = False,
) -> list[dict[str, str]]:
    out = []
    for r in rows:
        if r["ticker"] != ticker:
            continue
        if int(r["reporting_year"]) != year:
            continue
        if r["standardized_item_name"] != item:
            continue
        is_comp = "comparative" in (r.get("notes") or "").lower()
        if is_comp != comparative:
            continue
        if basis and r["statement_basis"] != basis:
            continue
        out.append(r)
    return out


CHECKS = [
    ("PIOC", 2025, "revenue", "separate", "33308611 / 33,309m"),
    ("PIOC", 2025, "operating_profit", "separate", "9196253"),
    ("PIOC", 2025, "profit_after_tax", "separate", "4876097"),
    ("KTML", 2025, "revenue", None, "~59,414m company"),
    ("ILP", 2023, "revenue", None, "119,200m"),
    ("ILP", 2023, "profit_after_tax", None, "20,172m"),
    ("ANL", 2021, "revenue", None, "22,070,230,674 abs or scaled"),
    ("ANL", 2022, "revenue", None, "33,768,785,938"),
    ("GATM", 2023, "revenue", "separate", "111,967,612"),
    ("GATM", 2023, "operating_profit", "separate", "10,617,523"),
    ("KML", 2025, "revenue", None, "~27,137m"),
    ("KML", 2025, "profit_after_tax", None, "~233.5m"),
    ("POWER", 2022, "revenue", None, "17,494,878 net"),
    ("MLCF", 2021, "revenue", None, "present"),
    ("BWCL", 2022, "revenue", None, "~103bn gross / net present"),
    ("LUCK", 2024, "revenue", None, "present"),
]


def main() -> None:
    rows = load()
    matched = 0
    checked = 0
    for ticker, year, item, basis, expect in CHECKS:
        checked += 1
        hits = find(rows, ticker, year, item, basis)
        print(f"=== {ticker} FY{year} {item} basis={basis or 'any'} ===")
        if not hits:
            print("  NOT FOUND")
            print(f"  expect: {expect}")
            continue
        matched += 1
        for r in hits[:4]:
            print(
                f"  basis={r['statement_basis']} text={r['original_value_text']} "
                f"norm={r['normalized_value']} unit={r['unit']} "
                f"page={r['source_pdf_page_number']} conf={r['extraction_confidence']}"
            )
        print(f"  expect: {expect}")
    print(f"\nReports with at least one hit: {matched}/{checked}")


if __name__ == "__main__":
    main()
