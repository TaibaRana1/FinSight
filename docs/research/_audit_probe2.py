"""Read-only probe 2."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    ratios = read(ROOT / "data/processed/phase6/financial_ratios.csv")
    # For key companies: which bases have available ratios
    for cid in ["DGKC", "MLCF", "LUCK", "ACPL", "ILP", "KOHC", "GATM", "ANL"]:
        rows = [
            r
            for r in ratios
            if r["company_id"] == cid
            and r["calculation_status"] == "available"
            and r["period_designation"] == "current"
        ]
        print(cid, "avail_ratio_rows", len(rows), "bases", Counter(r["reporting_basis"] for r in rows))
        # group sizes participation
        buckets = defaultdict(set)
        for r in ratios:
            if r["calculation_status"] != "available" or r["period_designation"] != "current":
                continue
            if r["peer_sector"] not in {"cement", "textile_composite"}:
                continue
            key = (r["peer_sector"], r["financial_year"], r["reporting_basis"], r["ratio_name"])
            buckets[key].add(r["company_id"])
        # max group size for this company
        sizes = []
        for key, members in buckets.items():
            if cid in members:
                sizes.append(len(members))
        print("  group sizes containing company:", Counter(sizes) if sizes else "NONE")

    # ANL company status vs obs
    cos = read(ROOT / "data/processed/phase6/companies.csv")
    anl = next(c for c in cos if c["company_id"] == "ANL")
    print("ANL company row", {k: anl[k] for k in anl if k in ("sample_status", "years_with_observations", "local_pdf_count", "missing_annual_years", "annual_years_collected")})

    # Phase10 summary metrics key
    s = read(ROOT / "data/processed/phase10/phase10_summary_metrics.csv")
    for r in s:
        if r["metric"] in (
            "p9_numerical_match_rate",
            "p9_evidence_support_yes_rate",
            "source_integrity",
            "repro_p7_matches_stored",
        ):
            print("P10", r["metric"], r["value"])

    # File inventory sizes
    files = [
        "data/processed/phase6/companies.csv",
        "data/processed/phase6/financial_observations.csv",
        "data/processed/phase6/financial_ratios.csv",
        "data/processed/phase6/temporal_metrics.csv",
        "data/processed/phase6/peer_groups.csv",
        "data/processed/phase6/data_quality.csv",
        "data/processed/phase7/peer_anomaly_results.csv",
        "data/processed/phase7/peer_comparison_dataset.csv",
        "data/processed/phase7/peer_exclusions.csv",
        "data/processed/phase7/peer_size_sensitivity.csv",
        "data/processed/phase8/cross_statement_results.csv",
        "data/processed/phase8/cross_statement_exclusions.csv",
        "data/processed/phase9/unified_findings.csv",
        "data/processed/phase9/explanations.csv",
        "data/processed/phase9/finding_evidence.csv",
        "data/processed/phase9/finding_relationships.csv",
        "data/processed/phase10/phase7_stability_results.csv",
        "data/processed/financial_observations_all.csv",
        "data/processed/phase4/financial_observations_all.csv",
    ]
    for rel in files:
        p = ROOT / rel
        rows = read(p)
        coset = set()
        years = set()
        for r in rows:
            for k in ("company_id", "ticker"):
                if r.get(k):
                    coset.add(r[k])
                    break
            for k in ("financial_year", "reporting_year"):
                if r.get(k):
                    years.add(str(r[k]))
                    break
        print(
            "FILE",
            rel,
            "rows",
            len(rows),
            "cols",
            len(rows[0]) if rows else 0,
            "cos",
            len(coset),
            "years",
            ",".join(sorted(years)[:8]),
        )


if __name__ == "__main__":
    main()
