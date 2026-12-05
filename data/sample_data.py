"""
Sample financial dataset for the FinScribe POC.

All companies and figures are FICTIONAL. They exist to give the
verification pipeline something concrete to check claims against —
the point of this POC is the pipeline, not the data source. In a
real deployment, this module is replaced by connectors to filings
(SEC/EDGAR), market data feeds, and a news API.

Each company has:
  - `periods`: ordered list of fiscal quarters, oldest to newest.
  - `statements`: per-period income statement / balance sheet / cash flow figures.
  - `market`: per-period closing stock price + shares outstanding snapshot.
  - `news`: dated snippets, some intentionally referencing an OLDER
    period than the latest filed data, to give the temporal-consistency
    checker something real to catch.
"""

COMPANIES = {
    "alpine-robotics": {
        "id": "alpine-robotics",
        "name": "Alpine Robotics Inc.",
        "ticker": "ALPR",
        "sector": "Industrial Automation",
        "periods": ["2024-Q2", "2024-Q3", "2024-Q4", "2025-Q1", "2025-Q2"],
        "latest_period": "2025-Q2",
        "statements": {
            "2024-Q2": {
                "revenue": 182_000_000, "cogs": 109_200_000, "net_income": 14_600_000,
                "total_assets": 640_000_000, "total_liabilities": 340_000_000, "total_equity": 300_000_000,
                "current_assets": 210_000_000, "current_liabilities": 150_000_000,
                "operating_cash_flow": 21_000_000, "shares_outstanding": 48_000_000,
            },
            "2024-Q3": {
                "revenue": 191_000_000, "cogs": 113_400_000, "net_income": 16_100_000,
                "total_assets": 655_000_000, "total_liabilities": 345_000_000, "total_equity": 310_000_000,
                "current_assets": 216_000_000, "current_liabilities": 152_000_000,
                "operating_cash_flow": 23_500_000, "shares_outstanding": 48_000_000,
            },
            "2024-Q4": {
                "revenue": 205_000_000, "cogs": 118_900_000, "net_income": 19_800_000,
                "total_assets": 671_000_000, "total_liabilities": 349_000_000, "total_equity": 322_000_000,
                "current_assets": 224_000_000, "current_liabilities": 149_000_000,
                "operating_cash_flow": 27_800_000, "shares_outstanding": 48_200_000,
            },
            "2025-Q1": {
                "revenue": 198_000_000, "cogs": 116_800_000, "net_income": 15_900_000,
                "total_assets": 682_000_000, "total_liabilities": 352_000_000, "total_equity": 330_000_000,
                "current_assets": 219_000_000, "current_liabilities": 153_000_000,
                "operating_cash_flow": 20_100_000, "shares_outstanding": 48_200_000,
            },
            "2025-Q2": {
                "revenue": 219_000_000, "cogs": 125_000_000, "net_income": 22_400_000,
                "total_assets": 701_000_000, "total_liabilities": 355_000_000, "total_equity": 346_000_000,
                "current_assets": 231_000_000, "current_liabilities": 148_000_000,
                "operating_cash_flow": 29_600_000, "shares_outstanding": 48_500_000,
            },
        },
        "market": {
            "2024-Q2": {"date": "2024-06-28", "close_price": 41.20},
            "2024-Q3": {"date": "2024-09-27", "close_price": 44.05},
            "2024-Q4": {"date": "2024-12-31", "close_price": 47.90},
            "2025-Q1": {"date": "2025-03-28", "close_price": 45.10},
            "2025-Q2": {"date": "2025-06-30", "close_price": 52.75},
        },
        "news": [
            {"date": "2025-07-02", "text": "Alpine Robotics announced a new warehouse-automation contract "
             "with a European logistics group, expected to contribute to H2 2025 revenue."},
            {"date": "2025-05-14", "text": "Analysts flagged softer Q1 2025 margins for Alpine Robotics amid "
             "rising component costs, before the company's Q2 rebound."},
            # Deliberately stale: references a full year *prior* to the latest filed quarter.
            {"date": "2025-06-20", "text": "A trade-press retrospective cited Alpine Robotics' fiscal 2024 "
             "full-year net income of $19.8 million as evidence of steady profitability."},
        ],
    },
    "meridian-foods": {
        "id": "meridian-foods",
        "name": "Meridian Foods Corp.",
        "ticker": "MRFC",
        "sector": "Packaged Foods",
        "periods": ["2024-Q2", "2024-Q3", "2024-Q4", "2025-Q1", "2025-Q2"],
        "latest_period": "2025-Q2",
        "statements": {
            "2024-Q2": {
                "revenue": 410_000_000, "cogs": 287_000_000, "net_income": 22_000_000,
                "total_assets": 950_000_000, "total_liabilities": 610_000_000, "total_equity": 340_000_000,
                "current_assets": 300_000_000, "current_liabilities": 260_000_000,
                "operating_cash_flow": 38_000_000, "shares_outstanding": 96_000_000,
            },
            "2024-Q3": {
                "revenue": 398_000_000, "cogs": 281_000_000, "net_income": 19_500_000,
                "total_assets": 946_000_000, "total_liabilities": 615_000_000, "total_equity": 331_000_000,
                "current_assets": 292_000_000, "current_liabilities": 264_000_000,
                "operating_cash_flow": 33_200_000, "shares_outstanding": 96_000_000,
            },
            "2024-Q4": {
                "revenue": 431_000_000, "cogs": 300_000_000, "net_income": 24_800_000,
                "total_assets": 960_000_000, "total_liabilities": 618_000_000, "total_equity": 342_000_000,
                "current_assets": 305_000_000, "current_liabilities": 258_000_000,
                "operating_cash_flow": 41_500_000, "shares_outstanding": 95_800_000,
            },
            "2025-Q1": {
                "revenue": 389_000_000, "cogs": 277_000_000, "net_income": 17_100_000,
                "total_assets": 955_000_000, "total_liabilities": 622_000_000, "total_equity": 333_000_000,
                "current_assets": 296_000_000, "current_liabilities": 267_000_000,
                "operating_cash_flow": 30_800_000, "shares_outstanding": 95_800_000,
            },
            "2025-Q2": {
                "revenue": 405_000_000, "cogs": 286_000_000, "net_income": 20_300_000,
                "total_assets": 964_000_000, "total_liabilities": 619_000_000, "total_equity": 345_000_000,
                "current_assets": 301_000_000, "current_liabilities": 262_000_000,
                "operating_cash_flow": 35_900_000, "shares_outstanding": 95_600_000,
            },
        },
        "market": {
            "2024-Q2": {"date": "2024-06-28", "close_price": 18.40},
            "2024-Q3": {"date": "2024-09-27", "close_price": 17.85},
            "2024-Q4": {"date": "2024-12-31", "close_price": 19.60},
            "2025-Q1": {"date": "2025-03-28", "close_price": 17.20},
            "2025-Q2": {"date": "2025-06-30", "close_price": 18.95},
        },
        "news": [
            {"date": "2025-07-05", "text": "Meridian Foods cited easing input-cost inflation as a driver of "
             "its Q2 2025 margin recovery."},
            {"date": "2025-04-18", "text": "Meridian Foods warned of continued pricing pressure in its snacks "
             "division following a soft Q1 2025."},
            # Deliberately stale reference for the temporal checker to catch.
            {"date": "2025-06-25", "text": "A quarterly sector roundup still described Meridian Foods' Q4 2024 "
             "revenue of $431 million as the company's 'current' top-line run rate."},
        ],
    },
}


def list_companies():
    return [
        {"id": c["id"], "name": c["name"], "ticker": c["ticker"], "sector": c["sector"]}
        for c in COMPANIES.values()
    ]


def get_company(company_id):
    return COMPANIES.get(company_id)
