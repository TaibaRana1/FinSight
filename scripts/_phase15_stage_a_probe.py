"""Read-only Stage A probes for Phase 15. Does not modify datasets."""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from psx_extraction.value_parsing import detect_unit  # noqa: E402
from rebuild_phase12a_outputs import _extra_unit_patterns, infer_unit_for_pdf  # noqa: E402


def load_obs():
    return list(
        csv.DictReader(
            (ROOT / "data/processed/expanded/financial_observations.csv").open(
                encoding="utf-8", newline=""
            )
        )
    )


def probe_units(cid: str, max_pdfs: int = 3) -> None:
    obs = load_obs()
    rows = [r for r in obs if r["company_id"] == cid]
    pdfs = sorted({r["source_pdf_relative_path"] for r in rows if r.get("source_pdf_relative_path")})
    print(f"==== {cid} pdfs={len(pdfs)}")
    for pdf_rel in pdfs[:max_pdfs]:
        pages = {
            int(r["source_pdf_page_number"])
            for r in rows
            if r.get("source_pdf_relative_path") == pdf_rel
            and str(r.get("source_pdf_page_number") or "").isdigit()
            and int(r["source_pdf_page_number"]) > 0
        }
        path = ROOT / pdf_rel
        print(f"PDF {pdf_rel} exists={path.exists()} pages_n={len(pages)}")
        if not path.exists():
            continue
        unit, scale, cur, evid = infer_unit_for_pdf(path, pages)
        print(f"  infer_unit_for_pdf => {unit=} {scale=} {cur=} evid={evid[:180]!r}")
        doc = fitz.open(str(path))
        # whole-doc phrase scan
        count = 0
        for pi in range(doc.page_count):
            text = doc[pi].get_text("text")
            for line in text.splitlines():
                ll = line.lower().strip()
                if any(
                    x in ll
                    for x in [
                        "rupees in",
                        "rs in",
                        "rs. in",
                        "'000",
                        "’000",
                        "in thousand",
                        "in million",
                        "amount in",
                        "figures in",
                    ]
                ):
                    print(f"  phrase p{pi+1}: {line.strip()[:160]}")
                    count += 1
                    if count >= 10:
                        break
            if count >= 10:
                break
        print("  statement-page detect:")
        for p in sorted(pages)[:6]:
            if 1 <= p <= doc.page_count:
                t = doc[p - 1].get_text("text")
                print(
                    f"   p{p} detect={detect_unit(t)} extra={_extra_unit_patterns(t)}"
                )
                for line in t.splitlines()[:20]:
                    if re.search(r"rupee|rs\.|pkr|000|million|thousand|amount", line, re.I):
                        print(f"      HDR: {line.strip()[:140]}")
        doc.close()


def probe_pso() -> None:
    print("==== PSO")
    # catalogs
    exp = json.loads((ROOT / "data/psx_collection/expansion_company_catalog.json").read_text(encoding="utf-8"))
    pso = next(c for c in exp["companies"] if c["ticker"] == "PSO")
    print("catalog industry", pso.get("industry"), "reports", [(r["reporting_year"], r.get("download_url")) for r in pso["reports"]])
    # inventory / expansion quality
    for rel in [
        "data/processed/company_expansion/expansion_quality_report.md",
        "data/processed/expanded/expansion_quality_report.md",
        "data/processed/company_expansion/coverage_comparison.csv",
    ]:
        p = ROOT / rel
        print("exists", rel, p.exists())
    # search processed for PSO observations
    hits = []
    for p in (ROOT / "data/processed").rglob("*.csv"):
        if p.stat().st_size > 80_000_000:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if re.search(r"(?m)^PSO,|,PSO,", text) or "PSO" in p.name:
            # count rough
            if "financial_observation" in p.name or "observation" in p.name.lower():
                hits.append(str(p.relative_to(ROOT)))
            elif "catalog" in p.name.lower() or "coverage" in p.name.lower() or "quality" in p.name.lower() or "inventory" in p.name.lower():
                hits.append(str(p.relative_to(ROOT)))
    print("processed hits mentioning PSO-ish files:", hits[:30])
    # expansion extracted?
    for cand in [
        ROOT / "data/processed/company_expansion",
        ROOT / "data/processed/expanded",
    ]:
        if not cand.exists():
            continue
        for p in cand.rglob("*"):
            if "PSO" in p.name:
                print(" named", p.relative_to(ROOT))
    # check if any obs file has company_id PSO
    obs = load_obs()
    print("expanded obs PSO rows", sum(1 for r in obs if r["company_id"] == "PSO"))
    # PDF page sample for revenue-like text
    for fy in ["FY2023.pdf", "FY2024.pdf"]:
        path = ROOT / "data/raw/company_expansion/oil_gas_marketing/PSO/annual" / fy
        if not path.exists():
            print("missing", fy)
            continue
        doc = fitz.open(str(path))
        print(fy, "pages", doc.page_count)
        found = 0
        for pi in range(min(doc.page_count, 250)):
            t = doc[pi].get_text("text")
            if re.search(r"statement of profit|profit or loss|revenue|turnover|sales", t, re.I):
                if re.search(r"\brevenue\b|\bturnover\b|\bsales\b", t, re.I):
                    print(f"  candidate P&L-ish p{pi+1}")
                    found += 1
                    if found >= 5:
                        break
        # unit inference fullscan brief
        unit, scale, cur, evid = infer_unit_for_pdf(path, set())
        print("  unit infer empty pages", unit, scale, evid[:120])
        doc.close()


def probe_admm() -> None:
    print("==== ADMM")
    base = ROOT / "data/raw/psx/textile/ADMM"
    print("annual", list((base / "annual").glob("*")))
    print("quarterly", list((base / "quarterly").glob("*")))
    # any alternate spellings
    for pat in ["*Artistic*", "*ADMM*", "*Denim*"]:
        hits = [p for p in ROOT.joinpath("data").rglob(pat) if ".git" not in str(p) and "node_modules" not in str(p)]
        print(pat, [str(h.relative_to(ROOT)) for h in hits[:20]])


def coverage_snapshot() -> None:
    print("==== coverage snapshot")
    inv = list(
        csv.DictReader(
            (ROOT / "data/processed/company_dataset_audit/company_inventory.csv").open(
                encoding="utf-8", newline=""
            )
        )
    )
    print("usable_cos", sum(1 for r in inv if int(r["observation_count_usable_current_abs_pkr"]) > 0))
    for r in inv:
        if r["company_id"] in {"ADMM", "ILP", "LUCK"} or r["industry_label"] == "Oil & Gas":
            print(
                r["company_id"],
                "obs",
                r["observation_count_total"],
                "usable",
                r["observation_count_usable_current_abs_pkr"],
                "consec",
                r["consecutive_usable_years"],
                "peer",
                r["participate_peer_relative"],
                "overall",
                r["overall_readiness"],
            )


if __name__ == "__main__":
    probe_admm()
    probe_units("ILP", max_pdfs=2)
    probe_units("LUCK", max_pdfs=2)
    probe_pso()
    coverage_snapshot()
