"""Stage A follow-up: schema samples, detect_unit unicode, PDF value spot-check."""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from psx_extraction.value_parsing import detect_unit  # noqa: E402
from rebuild_phase12a_outputs import _extra_unit_patterns  # noqa: E402


def main() -> None:
    obs_path = ROOT / "data/processed/expanded/financial_observations.csv"
    with obs_path.open(encoding="utf-8") as f:
        obs = list(csv.DictReader(f))
    print("schema", list(obs[0].keys())[:40])

    for ticker in ["ILP", "LUCK"]:
        rows = [r for r in obs if r["company_id"] == ticker and r.get("period_type") == "current"]
        print(f"==== {ticker} current={len(rows)} avail={Counter(r.get('availability_status') for r in rows)}")
        print(" unit", Counter(r.get("unit") for r in rows))
        for metric in ["revenue", "total_assets", "profit_after_tax", "equity", "gross_profit"]:
            hits = [r for r in rows if r.get("standardized_item_name") == metric]
            if not hits:
                print(f"  {metric}: NONE")
                continue
            r = sorted(hits, key=lambda x: x.get("financial_year") or "")[0]
            print(
                f"  {r.get('financial_year')}/{r.get('reporting_basis')}/{metric}: "
                f"raw={r.get('original_value_text')} num={r.get('original_value_numeric')} "
                f"unit={r.get('unit')} scale={r.get('unit_scale_factor')} "
                f"analysis={r.get('analysis_value_pkr')} avail={r.get('availability_status')} "
                f"page={r.get('source_page_number')} pdf={r.get('source_pdf_relative_path')}"
            )

    tests = [
        "(Rupees '000)",
        "(Rupees ’000)",
        "(Rupees ‘000)",
        "(PKR in ‘000’)",
        "(PKR in '000')",
        "(RUPEES IN ‘000)",
        "(Amounts in Rs. '000)",
        "Rupees",
    ]
    print("==== detect_unit / _extra_unit_patterns")
    for t in tests:
        print(repr(t), "detect=", detect_unit(t), "extra=", _extra_unit_patterns(t))
        for i, ch in enumerate(t):
            if ord(ch) > 127 or ch in "'\"`":
                print(f"  cp[{i}]={ch!r} U+{ord(ch):04X}")

    # Spot-check: open ILP FY2021 page 96 and LUCK FY2021 page 191 for header + nearby numbers
    checks = [
        ("ILP", ROOT / "data/raw/psx/textile/ILP/annual/FY2021.pdf", 96),
        ("ILP", ROOT / "data/raw/psx/textile/ILP/annual/FY2022.pdf", 45),
        ("LUCK", ROOT / "data/raw/psx/cement/LUCK/annual/FY2021.pdf", 191),
        ("LUCK", ROOT / "data/raw/psx/cement/LUCK/annual/FY2022.pdf", 226),
    ]
    print("==== PDF statement page headers")
    for label, path, page in checks:
        if not path.exists():
            print(label, path, "MISSING")
            continue
        doc = fitz.open(str(path))
        text = doc[page - 1].get_text("text")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        hdrs = [ln for ln in lines[:40] if re.search(r"000|thousand|million|rupee|pkr|rs\.?", ln, re.I)]
        print(f"{label} {path.name} p{page}:")
        for h in hdrs[:8]:
            print("  HDR", repr(h), "->", detect_unit(h), _extra_unit_patterns(h))
        # show first numeric-looking lines
        nums = [ln for ln in lines if re.search(r"\d{1,3}(,\d{3})+", ln)][:5]
        for n in nums:
            print("  NUM", n[:120])
        doc.close()

    # Coverage snapshot all 34
    with (ROOT / "data/processed/expanded/companies.csv").open(encoding="utf-8") as f:
        cos = list(csv.DictReader(f))
    with (ROOT / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv").open(
        encoding="utf-8"
    ) as f:
        ready = {r["company_id"]: r for r in csv.DictReader(f)}

    print("==== coverage all companies")
    print(
        "company,obs,usable_current,years,consec,peer,cross,hist,evidence,overall"
    )
    for c in cos:
        cid = c["company_id"]
        rows = [r for r in obs if r["company_id"] == cid]
        usable = [
            r
            for r in rows
            if r.get("period_type") == "current"
            and r.get("availability_status") == "available"
            and (r.get("analysis_value_pkr") or "").strip() not in {"", "None"}
        ]
        years = sorted({int(r["financial_year"]) for r in usable if r.get("financial_year")})
        consec = 0
        run = 0
        prev = None
        for y in years:
            if prev is not None and y == prev + 1:
                run += 1
            else:
                run = 1
            consec = max(consec, run)
            prev = y
        rdy = ready.get(cid, {})
        print(
            f"{cid},{len(rows)},{len(usable)},{years},{consec},"
            f"{rdy.get('participate_peer_relative')},{rdy.get('participate_cross_statement')},"
            f"{rdy.get('participate_historical')},{rdy.get('participate_evidence')},"
            f"{rdy.get('overall_readiness')}"
        )

    # PSO expansion metrics
    pso_path = ROOT / "data/processed/company_expansion/new_company_financial_observations.csv"
    with pso_path.open(encoding="utf-8") as f:
        pso = [r for r in csv.DictReader(f) if r.get("company_symbol") == "PSO"]
    print("==== PSO expansion obs", len(pso))
    print(" metrics", Counter(r.get("standardized_item_name") for r in pso))
    print(" years", Counter(r.get("financial_year") for r in pso))
    print(" bases", Counter(r.get("reporting_basis") for r in pso))
    print(" units", Counter(r.get("unit") for r in pso))
    print(" statements", Counter(r.get("statement_type") for r in pso))

    # ADMM catalog
    for cat in [
        ROOT / "data/metadata/baseline_company_catalog.json",
        ROOT / "data/metadata/company_catalog.json",
        ROOT / "data/raw/psx/company_catalog.json",
    ]:
        if cat.exists():
            text = cat.read_text(encoding="utf-8")
            if "ADMM" in text:
                print("ADMM found in", cat)


if __name__ == "__main__":
    main()
