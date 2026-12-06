"""Spot-check ILP/LUCK PDF statement pages against extracted numeric values."""
from __future__ import annotations

import re
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]


def page_text(pdf: Path, page: int) -> str:
    doc = fitz.open(str(pdf))
    text = doc[page - 1].get_text("text")
    doc.close()
    return text


def find_near(text: str, needle: str, value: str) -> bool:
    low = text.lower()
    return needle.lower() in low and value.replace(",", "") in text.replace(",", "")


def main() -> None:
    checks = [
        # company, pdf, page, label_hint, expected_raw, expected_header_substr
        (
            "ILP_FY2021_rev",
            ROOT / "data/raw/psx/textile/ILP/annual/FY2021.pdf",
            97,
            "revenue",
            "54,962,265",
            "Rupees",
        ),
        (
            "ILP_FY2021_assets",
            ROOT / "data/raw/psx/textile/ILP/annual/FY2021.pdf",
            96,
            "total assets",
            "60,694,839",
            "Rupees",
        ),
        (
            "ILP_FY2022_rev",
            ROOT / "data/raw/psx/textile/ILP/annual/FY2022.pdf",
            45,
            "revenue",
            "90,894,049",
            "Rupees",
        ),
        (
            "LUCK_FY2021_unconsol_rev",
            ROOT / "data/raw/psx/cement/LUCK/annual/FY2021.pdf",
            192,
            "turnover",
            "62,940,805",
            "PKR",
        ),
        (
            "LUCK_FY2021_unconsol_assets",
            ROOT / "data/raw/psx/cement/LUCK/annual/FY2021.pdf",
            191,
            "total assets",
            "156,368,062",
            "PKR",
        ),
        (
            "LUCK_FY2021_consol_rev_suspect",
            ROOT / "data/raw/psx/cement/LUCK/annual/FY2021.pdf",
            237,
            "revenue",
            "31.1",
            "PKR",
        ),
    ]
    for name, pdf, page, hint, raw, hdr in checks:
        text = page_text(pdf, page)
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        headers = [ln for ln in lines if re.search(r"000|thousand|million|pkr|rupee", ln, re.I)][:6]
        has_val = raw in text or raw.replace(",", "") in text.replace(",", "")
        # show lines containing value
        val_lines = [ln for ln in lines if raw.replace(",", "") in ln.replace(",", "")][:4]
        hint_lines = [ln for ln in lines if hint.lower() in ln.lower()][:4]
        print(f"==== {name} p{page} value_found={has_val}")
        for h in headers:
            print("  HDR", repr(h))
        for ln in hint_lines:
            print("  HINT", ln[:140])
        for ln in val_lines:
            print("  VAL", ln[:140])
        # context around 31.1 specifically
        if raw == "31.1":
            for i, ln in enumerate(lines):
                if "31.1" in ln:
                    print("  CTX", lines[max(0, i - 2) : i + 3])


if __name__ == "__main__":
    main()
