"""Structured audit of independent-source mismatches (stored snapshots only)."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

FFI = Path(__file__).resolve().parents[2]
REPO = FFI.parent
for extra in (FFI, FFI / "data_ingestion", FFI / "initial_verification", REPO):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import mid2_web  # noqa: E402
import multi_source as M  # noqa: E402
import sbp_fsa as sbp  # noqa: E402
from stage_b_loader import load_rows  # noqa: E402


def pct_bucket(pct):
    if pct is None:
        return "none"
    a = abs(pct)
    if a < 1:
        return "<1%"
    if a < 5:
        return "<5%"
    if a < 20:
        return "<20%"
    return ">=20%"


def classify_cause(row: dict) -> str:
    reason = row.get("reason") or ""
    metric = row.get("metric") or ""
    pct = abs(row.get("pct") or 0)
    note = (M.METRICS.get(metric) or {}).get("definition_note")
    if reason == "definition_may_differ" or note:
        return "definition_difference_flagged"
    if reason == "providers_disagree":
        return "providers_disagree"
    if reason == "beyond_tolerance" and pct < 1:
        return "near_tolerance_rounding"
    if reason == "beyond_tolerance" and metric in {
        "OperatingProfit", "CashAndEquivalents", "TotalEquity", "TotalLiabilities",
        "NetChangeInCash", "TotalBorrowings",
    }:
        return "likely_definition_or_scope"
    if reason == "beyond_tolerance" and pct >= 20:
        return "large_numerical_disagreement"
    if reason == "beyond_tolerance":
        return "numerical_disagreement"
    return f"other:{reason}"


def main() -> None:
    mid2_web._load_bundle_cached.cache_clear()
    cov = mid2_web.independent_source_coverage(refresh=True)
    print("COUNTS", json.dumps(cov["report_figures"]["counts"], indent=2))
    print("TOTAL", cov["report_figures"]["total"])

    mismatches = []
    basis_matrix = Counter()
    for company in mid2_web.eligible_companies()["companies"]:
        for year in company.get("years") or []:
            t, p = company["ticker"], year["period"]
            if not mid2_web.available(t, p):
                continue
            b = mid2_web.load_bundle(t, p)
            ext = b["external_verification"]
            for r in ext.get("results") or []:
                if r.get("scope") != "report":
                    continue
                basis_matrix[f"{r.get('basis')}:{r.get('status')}"] += 1
                if r.get("status") != "Mismatch":
                    continue
                comps = r.get("comparisons") or []
                sbp_c = next((c for c in comps if c.get("provider_id") == "sbp_fsa"), {})
                psx_c = next((c for c in comps if c.get("provider_id") == "psx_dps"), {})
                item = {
                    "company": t,
                    "period": p,
                    "metric": r.get("metric"),
                    "basis": r.get("basis"),
                    "reason": r.get("reason_code"),
                    "pct": r.get("pct_difference"),
                    "diff": r.get("difference"),
                    "primary": r.get("primary_value"),
                    "indep": r.get("independent_value"),
                    "sbp_status": sbp_c.get("status"),
                    "sbp_reason": sbp_c.get("reason_code"),
                    "psx_status": psx_c.get("status"),
                    "psx_reason": psx_c.get("reason_code"),
                    "explanation": (r.get("explanation") or "")[:220],
                }
                item["cause"] = classify_cause(item)
                mismatches.append(item)

    print("MISMATCH", len(mismatches))
    print("BY_METRIC", Counter(m["metric"] for m in mismatches))
    print("BY_COMPANY", Counter(m["company"] for m in mismatches).most_common(20))
    print("BY_REASON", Counter(m["reason"] for m in mismatches))
    print("BY_BASIS", Counter(m["basis"] for m in mismatches))
    print("BY_CAUSE", Counter(m["cause"] for m in mismatches))
    print("PCT", Counter(pct_bucket(m["pct"]) for m in mismatches))
    print("BASIS_MATRIX", dict(basis_matrix))

    out = FFI / "tests" / "audits" / "mismatch_investigation.json"
    out.write_text(json.dumps({
        "counts": cov["report_figures"]["counts"],
        "mismatch_total": len(mismatches),
        "by_cause": dict(Counter(m["cause"] for m in mismatches)),
        "by_metric": dict(Counter(m["metric"] for m in mismatches)),
        "by_company": dict(Counter(m["company"] for m in mismatches)),
        "rows": mismatches,
    }, indent=2), encoding="utf-8")
    print("WROTE", out)

    # FFC diagnostics
    cmap = sbp.load_company_map()
    print("FFC_UNMAPPED", json.dumps(cmap.get("unmapped", {}).get("FFC"), indent=2))
    rows = [r for r in load_rows() if r.get("ticker") == "FFC"]
    ends = sorted({r.get("fiscal_year_end_date") for r in rows if r.get("fiscal_year_end_date")})
    print("FFC_STAGE_B_ENDS", ends[:20], "n_rows", len(rows))
    for period in ("FY2025", "FY2024", "FY2023"):
        if mid2_web.available("FFC", period):
            cleaned = json.loads(mid2_web.bundle_paths("FFC", period)["cleaned"].read_text(encoding="utf-8"))
            print("FFC", period, "basis", cleaned.get("basis"),
                  "period_ends", sorted({
                      (cleaned.get("periods") or {}).get(period, {}).get("year_ended")
                      or None
                  }))


if __name__ == "__main__":
    main()
