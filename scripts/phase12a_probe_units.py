#!/usr/bin/env python3
from pathlib import Path

import fitz

RELS = [
    "data/raw/company_expansion/oil_gas_marketing/PSO/annual/FY2024.pdf",
    "data/raw/company_expansion/fertilizer/FFC/annual/FY2024.pdf",
    "data/raw/company_expansion/refinery/ATRL/annual/FY2024.pdf",
    "data/raw/company_expansion/pharmaceuticals/SEARL/annual/FY2024.pdf",
    "data/raw/company_expansion/food_consumer/NATF/annual/FY2024.pdf",
    "data/raw/company_expansion/oil_gas_marketing/SNGP/annual/FY2024.pdf",
]


def main() -> None:
    for rel in RELS:
        doc = fitz.open(rel)
        hits = []
        for i in range(doc.page_count):
            t = doc[i].get_text("text")
            low = t.lower()
            if "rupee" not in low and "rs." not in low and "rs " not in low:
                continue
            if not any(x in low for x in ["000", "thousand", "million", "billion"]):
                continue
            for line in t.splitlines():
                ll = line.lower()
                if any(k in ll for k in ["rupee", "rs.", "rs "]) and any(
                    x in ll for x in ["000", "thousand", "million", "billion"]
                ):
                    hits.append((i + 1, line.strip()[:140]))
                    if len(hits) >= 4:
                        break
            if len(hits) >= 4:
                break
        print(Path(rel).parts[-3], hits)


if __name__ == "__main__":
    main()
