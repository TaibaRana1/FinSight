"""Verify LUCK consolidated revenue page column structure."""
from __future__ import annotations

from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    (2021, ROOT / "data/raw/psx/cement/LUCK/annual/FY2021.pdf", 237),
    (2022, ROOT / "data/raw/psx/cement/LUCK/annual/FY2022.pdf", 274),
    (2023, ROOT / "data/raw/psx/cement/LUCK/annual/FY2023.pdf", 282),
    (2024, ROOT / "data/raw/psx/cement/LUCK/annual/FY2024.pdf", 288),
]


def main() -> None:
    for year, pdf, page in PAGES:
        doc = fitz.open(str(pdf))
        text = doc[page - 1].get_text("text")
        doc.close()
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        print(f"==== FY{year} p{page}")
        for i, ln in enumerate(lines):
            if "revenue" in ln.lower() or ln == "31.1" or "267,725,109" in ln or "402,158" in ln or "459,459" in ln or "489,363" in ln:
                ctx = lines[max(0, i - 3) : i + 6]
                print("---")
                for c in ctx:
                    print(repr(c))


if __name__ == "__main__":
    main()
