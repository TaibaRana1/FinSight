"""One-off Phase 5 catalog URL patches. Safe to re-run."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "psx_collection" / "company_catalog.json"

UPDATES: dict[str, dict] = {
    "MLCF": {
        "_years": (2021, 2025),
        "_notes": (
            "FY2021 PSX DPS annual report verified; "
            "FY2022-FY2025 already collected from company/PSX sources."
        ),
        2021: (
            "https://dps.psx.com.pk/company/MLCF",
            "https://dps.psx.com.pk/download/document/171438.pdf",
        ),
    },
    "ACPL": {
        "_years": (2022, 2025),
        "_notes": (
            "FY2022-FY2023 company/PSX annual reports verified; "
            "FY2024-FY2025 collected. FY2021 remains manual."
        ),
        2022: (
            "https://attockcement.com/investor-relation/",
            "https://www.attockcement.com/wp-content/uploads/2022/11/ACPL-AR-2022.pdf",
        ),
        2023: (
            "https://attockcement.com/investor-relation/",
            "https://www.attockcement.com/wp-content/uploads/2023/09/Attock-Cement-Annual-Report-2023_1.pdf",
        ),
    },
    "KML": {
        "_years": (2024, 2025),
        "_notes": (
            "FY2024 company-hosted and FY2025 PSX DPS annual reports verified. "
            "FY2021-FY2023 remain manual."
        ),
        2024: (
            "https://www.kohinoormills.com/",
            "https://www.kohinoormills.com/wp-content/uploads/2025/01/KMLAnnualReport2024.pdf",
        ),
        2025: (
            "https://dps.psx.com.pk/company/KML",
            "https://dps.psx.com.pk/download/document/261721.pdf",
        ),
    },
    "ANL": {
        "_years": (2021, 2025),
        "_notes": (
            "FY2021 PSX DPS and FY2022-FY2025 company-hosted annual reports verified "
            "under azgard9.com/financial/."
        ),
        2021: (
            "https://dps.psx.com.pk/company/ANL",
            "https://dps.psx.com.pk/download/document/176740.pdf",
        ),
        2022: (
            "https://azgard9.com/",
            "https://azgard9.com/financial/Annual%20Year%20Ended%2030-06-2022.pdf",
        ),
        2023: (
            "https://azgard9.com/",
            "https://azgard9.com/financial/Annual%20Year%20Ended%2030-06-2023.pdf",
        ),
    },
}


def main() -> None:
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    for company in cat["companies"]:
        ticker = company["ticker"]
        if ticker not in UPDATES:
            continue
        update = UPDATES[ticker]
        ey, ly = update["_years"]
        try:
            cur_e = int(company.get("earliest_available_year") or ey)
            cur_l = int(company.get("latest_available_year") or ly)
        except (TypeError, ValueError):
            cur_e, cur_l = ey, ly
        company["earliest_available_year"] = min(cur_e, ey)
        company["latest_available_year"] = max(cur_l, ly)
        company["notes"] = update["_notes"]
        for report in company["reports"]:
            year = report["reporting_year"]
            if year in update and isinstance(update[year], tuple):
                src, url = update[year]
                report["source_page_url"] = src
                report["download_url"] = url
                report.pop("manual_status", None)

    CATALOG.write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    local: set[tuple[str, str]] = set()
    for pdf in (ROOT / "data" / "raw" / "psx").rglob("FY*.pdf"):
        local.add((pdf.parent.parent.name, pdf.stem))

    need: list[str] = []
    manual: list[str] = []
    for company in cat["companies"]:
        for report in company["reports"]:
            key = (company["ticker"], report["reporting_period"])
            if key in local:
                continue
            if report.get("download_url"):
                need.append(f"{company['ticker']} {report['reporting_period']}")
            else:
                manual.append(f"{company['ticker']} {report['reporting_period']}")

    print("patched:", ", ".join(sorted(UPDATES)))
    print("need_download", len(need))
    print(", ".join(need))
    print("still_manual", len(manual))
    print(", ".join(manual))


if __name__ == "__main__":
    main()
