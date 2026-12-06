"""Read-only audit probe. Does not write phase outputs."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(path: Path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    obs = read(ROOT / "data/processed/phase6/financial_observations.csv")
    ratios = read(ROOT / "data/processed/phase6/financial_ratios.csv")
    cur = [r for r in obs if r["period_designation"] == "current"]

    inputs: set[str] = set()
    for r in ratios:
        if r.get("numerator_metric"):
            inputs.add(r["numerator_metric"])
        if r.get("denominator_metric"):
            inputs.add(r["denominator_metric"])
    # debt_to_equity may use borrowings via formula notes
    p8 = {
        "profit_after_tax",
        "operating_cash_flow",
        "revenue",
        "trade_receivables",
        "inventory",
        "cost_of_sales",
        "finance_cost",
        "short_term_borrowings",
        "long_term_borrowings",
        "capital_expenditure",
        "investing_cash_flow",
        "total_assets",
        "total_liabilities",
        "equity",
    }

    print("RATIOS", len(ratios), Counter(r["calculation_status"] for r in ratios))
    print("RATIO_NAMES", sorted({r["ratio_name"] for r in ratios}))
    print("RATIO_INPUTS", sorted(inputs))

    print("METRIC_TABLE")
    for m in sorted({r["metric_name"] for r in cur}):
        rows = [r for r in cur if r["metric_name"] == m]
        avail = [r for r in rows if r["availability_status"] == "available"]
        unk = [r for r in rows if r["availability_status"] == "unit_unknown"]
        cos = sorted({r["company_id"] for r in avail})
        yrs = sorted({r["financial_year"] for r in avail})
        miss_pct = 100 * (1 - len(avail) / len(rows)) if rows else 0
        print(
            f"{m}|avail={len(avail)}/{len(rows)}|unk={len(unk)}|"
            f"cos={len(cos)}|yrs={','.join(yrs)}|miss%={miss_pct:.1f}|"
            f"p7={m in inputs}|p8={m in p8}"
        )

    ppe = [
        m
        for m in {r["metric_name"] for r in obs}
        if any(x in m.lower() for x in ("ppe", "depreciation", "property_plant"))
    ]
    print("PPE_LIKE", ppe)

    gatm = [r for r in cur if r["company_id"] == "GATM"]
    print("GATM_BASES", Counter(r["reporting_basis"] for r in gatm))
    print(
        "GATM_REV",
        Counter(
            (r["reporting_basis"], r["availability_status"])
            for r in gatm
            if r["metric_name"] == "revenue"
        ),
    )

    pairs: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in cur:
        pairs[(r["company_id"], r["financial_year"])].add(r["reporting_basis"])
    both = [(k, v) for k, v in pairs.items() if "separate" in v and "unconsolidated" in v]
    print("BOTH_SEP_UNCONSOL", len(both))
    print("EXAMPLES", both[:10])

    # companies with only unconsolidated (no separate)
    only_u = [
        (k, v)
        for k, v in pairs.items()
        if "unconsolidated" in v and "separate" not in v
    ]
    print("ONLY_UNCONSOL_CY", len(only_u), only_u[:15])

    comp = read(ROOT / "data/processed/phase7/peer_comparison_dataset.csv")
    gsize = {}
    for r in comp:
        gsize[r["peer_group_id"]] = int(r["peer_group_size"])
    print("PEER_GROUP_SIZES", Counter(gsize.values()), "n", len(gsize))

    # Why n=6 collapses: count eligible buckets by size before filter
    from collections import defaultdict as dd

    buckets = dd(set)
    for r in ratios:
        if r.get("calculation_status") != "available":
            continue
        if r.get("period_designation") != "current":
            continue
        key = (
            r["peer_sector"],
            r["financial_year"],
            r["reporting_basis"],
            r["ratio_name"],
        )
        buckets[key].add(r["company_id"])
    size_hist = Counter(len(v) for v in buckets.values())
    print("RAW_ELIGIBLE_BUCKET_SIZES", dict(sorted(size_hist.items())))
    print("BUCKETS_GE6", sum(1 for v in buckets.values() if len(v) >= 6))
    print("BUCKETS_GE5", sum(1 for v in buckets.values() if len(v) >= 5))
    print("BUCKETS_GE4", sum(1 for v in buckets.values() if len(v) >= 4))

    # Trace 3 findings
    p7 = read(ROOT / "data/processed/phase7/peer_anomaly_results.csv")
    p9u = read(ROOT / "data/processed/phase9/unified_findings.csv")
    p9e = read(ROOT / "data/processed/phase9/explanations.csv")
    p9ev = read(ROOT / "data/processed/phase9/finding_evidence.csv")
    obs_by_id = {r["observation_id"]: r for r in obs}

    traces = []
    for row in p7:
        if row.get("is_anomaly") != "yes":
            continue
        if int(row.get("method_agreement_count") or 0) < 3:
            continue
        traces.append(("p7", row))
        if len(traces) >= 2:
            break
    p8 = read(ROOT / "data/processed/phase8/cross_statement_results.csv")
    for row in p8:
        if row["detection_status"] in {
            "potential_inconsistency",
            "detected_inconsistency",
        }:
            traces.append(("p8", row))
            break

    print("TRACES")
    for kind, row in traces:
        fid = row["anomaly_id"]
        u = next((x for x in p9u if x["source_finding_id"] == fid), None)
        exp = next((x for x in p9e if x.get("source_finding_ids", "").find(fid) >= 0 and not x["finding_category"].startswith("combined")), None)
        evs = [e for e in p9ev if u and e["explanation_id"] == u["explanation_id"]]
        print("---", kind, fid)
        print("  company", row["company_id"], row["financial_year"], row["reporting_basis"])
        print("  unified", u["explanation_id"] if u else None, u["evidence_completeness"] if u else None)
        print("  evidence_n", len(evs))
        for e in evs[:4]:
            oid = e["source_observation_id"]
            src = obs_by_id.get(oid)
            print(
                "   ",
                e["metric_name"],
                e["financial_value"],
                "page",
                e["pdf_page"],
                "file",
                e["report_filename"],
                "obs_ok",
                bool(src),
                "path",
                (src or {}).get("source_pdf_relative_path"),
            )
        if exp:
            print("  expl_snip", exp["explanation_text"][:220].replace("\n", " "))

    # Phase10 stored jaccard reproduce
    stab = read(ROOT / "data/processed/phase10/phase7_stability_results.csv")
    print("P10_STAB")
    for r in stab:
        print(r["other_config"], r["jaccard_overall"], r["baseline_flag_count"], r["other_flag_count"])

    # ILP unit_unknown
    ilp = [r for r in cur if r["company_id"] == "ILP"]
    print("ILP_AVAIL", Counter(r["availability_status"] for r in ilp))
    print("ILP in P7?", any(r["company_id"] == "ILP" for r in p7))
    print("DGKC/MLCF/LUCK/ACPL in P7?", {c: any(r["company_id"] == c for r in p7) for c in ["DGKC", "MLCF", "LUCK", "ACPL", "ILP"]})

    # duplicate observation check
    keys = [
        (
            r["company_id"],
            r["financial_year"],
            r["reporting_basis"],
            r["metric_name"],
            r["period_designation"],
        )
        for r in obs
    ]
    print("DUP_KEY_COUNT", len(keys) - len(set(keys)))

    # fiscal year ends
    print("FY_ENDS", Counter(r.get("fiscal_year_end_date") for r in cur if r["availability_status"] == "available").most_common(8))


if __name__ == "__main__":
    main()
