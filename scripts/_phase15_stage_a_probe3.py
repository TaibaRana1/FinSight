"""Stage A: correct schema fields, ILP/LUCK samples, PSO inventory, readiness keys."""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    obs = read_csv(ROOT / "data/processed/expanded/financial_observations.csv")
    cos = read_csv(ROOT / "data/processed/expanded/companies.csv")
    ready = {
        r["company_id"]: r
        for r in read_csv(
            ROOT / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv"
        )
    }
    inv = {
        r["company_id"]: r
        for r in read_csv(ROOT / "data/processed/company_dataset_audit/company_inventory.csv")
    }

    print("period_designation", Counter(r.get("period_designation") for r in obs))
    print("availability", Counter(r.get("availability_status") for r in obs))

    for ticker in ["ILP", "LUCK"]:
        rows = [r for r in obs if r["company_id"] == ticker]
        cur = [r for r in rows if r.get("period_designation") == "current"]
        print(f"==== {ticker} total={len(rows)} current={len(cur)}")
        print(" avail", Counter(r.get("availability_status") for r in rows))
        print(" unit", Counter(r.get("unit") for r in rows))
        print(" years", Counter(r.get("financial_year") for r in cur))
        print(" basis", Counter(r.get("reporting_basis") for r in cur))
        print(" metrics", Counter(r.get("standardized_metric_name") for r in cur).most_common(15))
        for metric in ["revenue", "total_assets", "profit_after_tax", "equity", "gross_profit", "operating_cash_flow"]:
            hits = [r for r in cur if r.get("standardized_metric_name") == metric]
            if not hits:
                print(f"  {metric}: NONE")
                continue
            for r in sorted(hits, key=lambda x: (x.get("financial_year") or "", x.get("reporting_basis") or ""))[:3]:
                print(
                    f"  {r['financial_year']}/{r['reporting_basis']}/{metric}: "
                    f"raw={r['original_value_text']} num={r['original_value_numeric']} "
                    f"norm={r['normalized_value_pkr']} analysis={r['analysis_value_pkr']} "
                    f"unit={r['unit']} scale={r['unit_scale_factor']} avail={r['availability_status']} "
                    f"page={r['source_pdf_page_number']} file={r['source_report_filename']}"
                )

    # coverage
    print("==== coverage")
    print("company,obs,usable_cur,years,consec,pdfs,peer,cross,hist,evid,overall")
    for c in cos:
        cid = c["company_id"]
        rows = [r for r in obs if r["company_id"] == cid]
        usable = [
            r
            for r in rows
            if r.get("period_designation") == "current"
            and r.get("availability_status") == "available"
            and (r.get("analysis_value_pkr") or "").strip() not in {"", "None"}
        ]
        years = sorted({int(float(r["financial_year"])) for r in usable if r.get("financial_year")})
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
        i = inv.get(cid, {})
        print(
            f"{cid},{len(rows)},{len(usable)},{';years}'},{consec},{i.get('local_pdf_count_disk')},"
            f"{rdy.get('participate_peer_relative')},{rdy.get('participate_cross_statement')},"
            f"{rdy.get('participate_historical')},{rdy.get('participate_evidence')},"
            f"{rdy.get('overall_readiness')}"
        )

    # readiness column names
    print("ready keys", list(next(iter(ready.values())).keys()))

    # PSO expansion file schema
    exp = read_csv(ROOT / "data/processed/company_expansion/new_company_financial_observations.csv")
    print("exp keys", list(exp[0].keys())[:25])
    # find PSO by any id-like field
    pso = []
    for r in exp:
        blob = "|".join(r.values()).upper()
        if "PSO" in blob and "PAKISTAN STATE OIL" in blob.upper() or r.get("ticker") == "PSO" or r.get("company_symbol") == "PSO":
            pso.append(r)
    # simpler
    pso = [r for r in exp if any(r.get(k) == "PSO" for k in r)]
    print("PSO rows", len(pso))
    if pso:
        print("PSO sample keys id fields", {k: pso[0].get(k) for k in pso[0] if "PSO" in str(pso[0].get(k))})
        print(" metrics", Counter(r.get("standardized_item_name") or r.get("standardized_metric_name") for r in pso))
        print(" years", Counter(r.get("financial_year") for r in pso))
        print(" unit", Counter(r.get("unit") for r in pso))
        print(" statement", Counter(r.get("statement_type") for r in pso))

    inv_exp = read_csv(ROOT / "data/processed/company_expansion/new_company_report_inventory.csv")
    for r in inv_exp:
        if "PSO" in "|".join(r.values()):
            print("inventory", r)

    cat = json.loads((ROOT / "data/psx_collection/expansion_company_catalog.json").read_text(encoding="utf-8"))
    for c in cat.get("companies", cat if isinstance(cat, list) else []):
        if isinstance(c, dict) and c.get("ticker") == "PSO":
            print("PSO catalog notes", c.get("notes"))
            print("PSO reports", [(x.get("reporting_year"), x.get("download_url") is not None) for x in c.get("reports", [])])

    # unit_unknown by company beyond ILP/LUCK
    unk = Counter()
    for r in obs:
        if r.get("availability_status") == "unit_unknown":
            unk[r["company_id"]] += 1
    print("unit_unknown by company", unk.most_common())

    # ADMM aliases
    raw = ROOT / "data/raw"
    hits = list(raw.rglob("*ADMM*")) + list(raw.rglob("*Artistic*")) + list(raw.rglob("*Denim*"))
    print("raw path hits", [str(h.relative_to(ROOT)) for h in hits][:30])


if __name__ == "__main__":
    main()
