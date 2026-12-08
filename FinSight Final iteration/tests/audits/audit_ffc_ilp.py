"""FFC year-end evidence + ILP / near-tolerance mismatch deep dive."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

FFI = Path(__file__).resolve().parents[2]
REPO = FFI.parent
for extra in (FFI, FFI / "data_ingestion", FFI / "initial_verification", REPO):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import mid2_web  # noqa: E402
import sbp_fsa as sbp  # noqa: E402
from stage_b_loader import load_rows, row_value  # noqa: E402


def main() -> None:
    rows = [r for r in load_rows() if r.get("ticker") == "FFC"]
    print("FFC rows", len(rows))
    print("year_ends", Counter(r.get("fiscal_year_end_date") for r in rows))
    print("bases", Counter(r.get("reporting_basis") for r in rows))
    for r in rows:
        if r.get("standardized_metric_name") == "revenue" and r.get("period_designation") == "current":
            v, _ = row_value(r)
            print("FFC REV", r.get("reporting_period"), r.get("reporting_basis"),
                  r.get("fiscal_year_end_date"), v, r.get("source_pdf_relative_path"))

    reg = mid2_web.load_registry()
    for e in reg.get("entries") or []:
        if e.get("ticker") == "FFC":
            print("REG", e.get("period"), "eligible", e.get("eligible"),
                  "fy_end", e.get("fiscal_year_end"), "reasons", e.get("reasons"),
                  "completeness", e.get("completeness"))

    # What does SBP publish for Fauji Fertilizer?
    # Peek at any company's snapshot notes - we need workbook org year-end.
    # Reconstruct from company_map candidate and check if we can load from another ticker? No.
    # Read EFERT snap year_end as fertilizer peer, and print map entry.
    for t in ("EFERT", "FATIMA"):
        try:
            snap = sbp.load_snapshot(t, "FY20_FY25")
            print(t, "SBP ye", snap["content"].get("year_end_month"),
                  "org", snap["content"].get("organisation"))
        except Exception as err:
            print(t, "err", err)

    # Public fact check via Stage B PDF path naming / metadata if present
    meta_path = FFI / "data" / "metadata" / "reports.csv"
    if meta_path.exists():
        for line in meta_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "FFC" in line.upper() or "Fauji Fertilizer" in line:
                print("META", line[:240])

    # ILP mismatches from investigation file
    inv = json.loads((FFI / "tests" / "audits" / "mismatch_investigation.json").read_text(encoding="utf-8"))
    ilp = [r for r in inv["rows"] if r["company"] == "ILP"]
    print("ILP mismatches", len(ilp), Counter(r["metric"] for r in ilp))
    for r in ilp[:12]:
        print(" ", r["period"], r["metric"], r["reason"], r["pct"], r["cause"])

    near = [r for r in inv["rows"] if r["cause"] == "near_tolerance_rounding"]
    print("NEAR", len(near))
    for r in near:
        print(" ", r["company"], r["period"], r["metric"], r["pct"], r["diff"], r["primary"], r["indep"])

    defn = [r for r in inv["rows"] if r["cause"] == "definition_difference_flagged"]
    print("DEFN metrics", Counter(r["metric"] for r in defn))

    # Check how many consolidated Basis Mismatch are source_basis_contradicted
    # (SBP equals consolidated) vs mere unavailable
    n_contra = n_unavail = 0
    for company in mid2_web.eligible_companies()["companies"]:
        for year in company.get("years") or []:
            t, p = company["ticker"], year["period"]
            if not mid2_web.available(t, p):
                continue
            b = mid2_web.load_bundle(t, p)
            for r in b["external_verification"].get("results") or []:
                if r.get("scope") != "report":
                    continue
                if r.get("status") == "Basis Mismatch":
                    n_contra += 1
                if r.get("basis") == "consolidated" and r.get("status") == "Unavailable":
                    if r.get("reason_code") == "basis_not_published":
                        n_unavail += 1
    print("BasisMismatch", n_contra, "consol Unavailable basis_not_published", n_unavail)


if __name__ == "__main__":
    main()
