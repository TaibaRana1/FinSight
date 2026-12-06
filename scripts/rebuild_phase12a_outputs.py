#!/usr/bin/env python3
"""Rebuild Phase 12A outputs: unit inference + Phase6-compatible expanded merge."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from psx_extraction.value_parsing import detect_unit  # noqa: E402
from prepare_phase6_canonical_datasets import (  # noqa: E402
    RATIO_SPECS,
    analysis_value,
    availability_status,
    build_observations as phase6_build_observations,
    is_comparative,
    parse_float,
    period_designation,
)

import fitz  # PyMuPDF

EXP_DIR = ROOT / "data" / "processed" / "company_expansion"
EXPANDED_DIR = ROOT / "data" / "processed" / "expanded"
PHASE6 = ROOT / "data" / "processed" / "phase6"
CATALOG = ROOT / "data" / "psx_collection" / "expansion_company_catalog.json"

OBS_FIELDS = list(
    csv.DictReader((EXP_DIR / "new_company_financial_observations.csv").open(encoding="utf-8"))
)[0].keys() if (EXP_DIR / "new_company_financial_observations.csv").exists() else []


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = fields or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _extra_unit_patterns(text: str) -> tuple[str, int | None, str]:
    """Additional evidence patterns beyond detect_unit()."""
    low = text.lower()
    if re.search(r"\(rupees in million\)|rupees in million|rs\.?\s*in\s*million", low):
        return "million", 1_000_000, "PKR"
    if re.search(
        r"\(rupees in thousand\)|rupees in thousand|rs\.?\s*in\s*thousand|"
        r"rupees\s*['’]?000['’]?|rs\.?\s*['’]?000['’]?|in\s*['’]000|"
        r"amount(?:s)?\s+in\s+rs\.?\s*['’]?000",
        low,
    ):
        return "thousand", 1000, "PKR"
    if re.search(r"rupees in billion|rs\.?\s*in\s*billion", low):
        return "billion", 1_000_000_000, "PKR"
    return detect_unit(text)


def infer_unit_for_pdf(pdf_path: Path, page_numbers: set[int]) -> tuple[str, int | None, str, str]:
    """Return (unit, scale, currency, evidence) from PDF pages near statements."""
    if not pdf_path.exists():
        return "unknown", None, "PKR", "pdf_missing"
    doc = fitz.open(str(pdf_path))
    pages = sorted(p for p in page_numbers if 1 <= p <= doc.page_count)
    expanded_pages: set[int] = set()
    for p in pages:
        for d in (-2, -1, 0, 1, 2, 3):
            expanded_pages.add(p + d)
    if not expanded_pages:
        expanded_pages = set(range(1, min(doc.page_count, 120) + 1))
    votes: Counter[str] = Counter()
    evidence = ""
    for p in sorted(expanded_pages):
        if p < 1 or p > doc.page_count:
            continue
        text = doc[p - 1].get_text("text")
        unit, scale, currency = _extra_unit_patterns(text)
        if unit != "unknown" and scale:
            votes[f"{unit}|{scale}|{currency}"] += 3  # prefer statement-neighbour pages
            if not evidence:
                for line in text.splitlines():
                    ll = line.lower()
                    if any(x in ll for x in ["000", "thousand", "million", "billion"]) and any(
                        k in ll for k in ["rupee", "rs.", "rs ", "amount"]
                    ):
                        evidence = f"p{p}:{line.strip()[:160]}"
                        break
                if not evidence:
                    evidence = f"p{p}:detect_unit={unit}"
    if not votes:
        for p in range(1, doc.page_count + 1):
            text = doc[p - 1].get_text("text")
            unit, scale, currency = _extra_unit_patterns(text)
            if unit != "unknown" and scale:
                votes[f"{unit}|{scale}|{currency}"] += 1
                if not evidence:
                    evidence = f"fullscan_p{p}:{unit}"
            if sum(votes.values()) >= 8:
                break
    if not votes:
        return "unknown", None, "PKR", "no_unit_evidence"
    top = votes.most_common(1)[0][0]
    unit, scale_s, currency = top.split("|")
    return unit, int(scale_s), currency, evidence


def apply_unit_inference(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    by_pdf: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by_pdf[r.get("source_pdf_relative_path") or ""].append(r)

    cache: dict[str, tuple[str, int | None, str, str]] = {}
    out: list[dict[str, str]] = []
    for pdf_rel, group in by_pdf.items():
        pages = set()
        for r in group:
            try:
                pages.add(int(r.get("source_pdf_page_number") or 0))
            except ValueError:
                pass
        if pdf_rel not in cache:
            cache[pdf_rel] = infer_unit_for_pdf(ROOT / pdf_rel, pages) if pdf_rel else (
                "unknown",
                None,
                "PKR",
                "no_path",
            )
            print(f"unit {pdf_rel}: {cache[pdf_rel]}", flush=True)
        unit, scale, currency, evidence = cache[pdf_rel]
        for r in group:
            rr = dict(r)
            if (rr.get("unit") or "").lower() in {"", "unknown"} and scale:
                rr["unit"] = unit
                rr["unit_scale_factor"] = str(scale)
                rr["currency"] = currency or rr.get("currency") or "PKR"
                raw = parse_float(rr.get("original_value_numeric"))
                if raw is not None:
                    rr["normalized_value"] = str(raw * scale)
                notes = rr.get("notes") or ""
                tag = f"unit_inferred_from_pdf:{evidence}"
                rr["notes"] = f"{notes};{tag}" if notes else tag
            out.append(rr)
    return out


def to_phase6_style(rows: list[dict[str, str]], peer_sector_fn) -> list[dict[str, Any]]:
    # Reuse Phase6 observation builder after ensuring required keys.
    prepared = []
    for r in rows:
        rr = dict(r)
        rr.setdefault("report_frequency", "annual")
        prepared.append(rr)
    built = phase6_build_observations(prepared)
    for b, src in zip(built, prepared):
        b["peer_sector"] = peer_sector_fn(src.get("sector") or src.get("ticker") or "")
        b["dataset_source"] = (
            "phase12a_anl_supplement"
            if "baseline_gap_fill" in (src.get("notes") or "")
            else "phase12a_expansion"
        )
    return built


def usable_analysis(row: dict[str, str]) -> bool:
    if (row.get("period_designation") or "") == "comparative":
        return False
    if (row.get("availability_status") or "") != "available":
        return False
    return parse_float(row.get("analysis_value_pkr")) is not None


def consecutive_years(years: list[int]) -> int:
    if not years:
        return 0
    s = sorted(set(years))
    best = cur = 1
    for i in range(1, len(s)):
        if s[i] == s[i - 1] + 1:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


def compute_ratios_phase6_style(obs: list[dict[str, str]]) -> list[dict[str, Any]]:
    bucket: dict[tuple, dict[str, float]] = defaultdict(dict)
    meta: dict[tuple, dict] = {}
    for o in obs:
        if not usable_analysis(o):
            continue
        key = (
            o["ticker"],
            int(o["financial_year"]),
            o.get("reporting_basis") or "unconsolidated",
        )
        item = o.get("standardized_metric_name") or o.get("metric_name")
        val = parse_float(o.get("analysis_value_pkr"))
        if item and val is not None:
            bucket[key][item] = val
            meta[key] = o
    rows = []
    for key, items in bucket.items():
        ticker, year, basis = key
        o0 = meta[key]
        for spec in RATIO_SPECS:
            name = spec["ratio_name"]
            num = spec.get("numerator")
            den = spec.get("denominator")
            if name == "quick_ratio":
                if all(k in items for k in ("current_assets", "inventory", "current_liabilities")):
                    den_v = items["current_liabilities"]
                    if den_v:
                        rows.append(
                            {
                                "company_id": ticker,
                                "ticker": ticker,
                                "sector": o0.get("sector", ""),
                                "reporting_year": year,
                                "statement_basis": basis,
                                "ratio_name": name,
                                "ratio_value": (items["current_assets"] - items["inventory"]) / den_v,
                                "dataset_source": o0.get("dataset_source", "phase12a_expansion"),
                            }
                        )
                continue
            if name == "debt_to_equity":
                debt = items.get("long_term_borrowings", 0.0) + items.get("short_term_borrowings", 0.0)
                if not debt and "total_liabilities" in items:
                    debt = items["total_liabilities"]
                eq = items.get("equity")
                if eq and debt:
                    rows.append(
                        {
                            "company_id": ticker,
                            "ticker": ticker,
                            "sector": o0.get("sector", ""),
                            "reporting_year": year,
                            "statement_basis": basis,
                            "ratio_name": name,
                            "ratio_value": debt / eq,
                            "dataset_source": o0.get("dataset_source", "phase12a_expansion"),
                        }
                    )
                continue
            if num in items and den in items and items[den] != 0:
                rows.append(
                    {
                        "company_id": ticker,
                        "ticker": ticker,
                        "sector": o0.get("sector", ""),
                        "reporting_year": year,
                        "statement_basis": basis,
                        "ratio_name": name,
                        "ratio_value": items[num] / items[den],
                        "dataset_source": o0.get("dataset_source", "phase12a_expansion"),
                    }
                )
    return rows


def peer_eligibility(obs: list[dict[str, str]]) -> tuple[list[dict], list[dict], int]:
    by_cell: dict[tuple, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for o in obs:
        if not usable_analysis(o):
            continue
        industry = o.get("sector") or ""
        year = int(o["financial_year"])
        basis = o.get("reporting_basis") or "unconsolidated"
        item = o.get("standardized_metric_name") or ""
        by_cell[(industry, year, basis)][o["ticker"]].add(item)

    peer_cells = []
    ready: set[str] = set()
    for (industry, year, basis), cos in sorted(by_cell.items()):
        if len(cos) < 3:
            continue
        tickers = sorted(cos)
        # group-level common indicators
        # find largest subset with >=3 cos and >=3 common indicators via greedy
        # Evaluate every target
        groups = set()
        for target in tickers:
            chosen = [target]
            for p in tickers:
                if p == target:
                    continue
                trial = chosen + [p]
                common = set.intersection(*(cos[t] for t in trial))
                if len(common) >= 3:
                    chosen.append(p)
            if len(chosen) >= 3:
                common = set.intersection(*(cos[t] for t in chosen))
                if len(common) >= 3:
                    key = (industry, year, basis, tuple(sorted(chosen)))
                    groups.add(key)
                    ready.update(chosen)
        for industry, year, basis, chosen_t in groups:
            common = set.intersection(*(cos[t] for t in chosen_t))
            peer_cells.append(
                {
                    "industry": industry,
                    "reporting_year": year,
                    "statement_basis": basis,
                    "companies": ";".join(chosen_t),
                    "company_count": len(chosen_t),
                    "common_indicators": ";".join(sorted(common)),
                    "common_indicator_count": len(common),
                    "eligible": "yes",
                }
            )

    cell_keys = {(c["industry"], c["reporting_year"], c["statement_basis"]) for c in peer_cells}
    company_rows = [
        {
            "company_id": t,
            "industry": next((o["sector"] for o in obs if o["ticker"] == t), ""),
            "peer_eligible": "yes" if t in ready else "no",
        }
        for t in sorted({o["ticker"] for o in obs})
    ]
    return peer_cells, company_rows, len(cell_keys)


def main() -> int:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    raw_obs = read_csv(EXP_DIR / "new_company_financial_observations.csv")
    inventory = read_csv(EXP_DIR / "new_company_report_inventory.csv")
    print(f"Loaded {len(raw_obs)} raw expansion observations", flush=True)

    inferred = apply_unit_inference(raw_obs)
    # keep ANL supplement rows if present in a separate file? currently not in new_company file
    write_csv(EXP_DIR / "new_company_financial_observations.csv", inferred, list(inferred[0].keys()))

    # rebuild catalog successfully_added using analysis values
    p6_style_new = to_phase6_style(
        [r for r in inferred if r.get("ticker") != "ANL"],
        peer_sector_fn=lambda s: s,
    )
    by_ticker = defaultdict(list)
    for o in p6_style_new:
        if usable_analysis(o):
            by_ticker[o["ticker"]].append(o)

    catalog_rows = []
    for co in catalog["companies"]:
        if co.get("selection_status") != "selected":
            continue
        t = co["ticker"]
        inv = [i for i in inventory if i["company_symbol"] == t and i.get("pdf_openable") == "yes"]
        # repair inventory openable flags if needed
        if not inv:
            inv = [
                i
                for i in inventory
                if i["company_symbol"] == t
                and i.get("pdf_path")
                and (ROOT / i["pdf_path"]).exists()
            ]
            for i in inv:
                i["pdf_openable"] = "yes"
        years = sorted({int(float(i["financial_year"])) for i in inv if i.get("financial_year")})
        usable = by_ticker.get(t, [])
        obs_years = sorted({int(o["financial_year"]) for o in usable})
        items = {o["standardized_metric_name"] for o in usable}
        has_core = "revenue" in items or (
            "operating_profit" in items and "total_assets" in items and "equity" in items
        )
        added = "yes" if (has_core and len(usable) >= 4) else "no"
        catalog_rows.append(
            {
                "company_symbol": t,
                "company_name": co["company_name"],
                "industry": co["industry"],
                "psx_listed": co.get("psx_listed", True),
                "official_website": co.get("official_website", ""),
                "investor_relations_url": co.get("investor_relations_url", ""),
                "psx_company_url": co.get("psx_company_url", ""),
                "years_collected": ";".join(str(y) for y in years),
                "years_with_usable_observations": ";".join(str(y) for y in obs_years),
                "usable_observation_count": len(usable),
                "successfully_added": added,
                "notes": co.get("notes", ""),
            }
        )
    write_csv(EXP_DIR / "new_company_catalog.csv", catalog_rows)

    # repair inventory pdf_openable for existing files
    for i in inventory:
        rel = i.get("pdf_path") or ""
        if rel and (ROOT / rel).exists():
            with (ROOT / rel).open("rb") as f:
                if f.read(5).startswith(b"%PDF"):
                    i["pdf_openable"] = "yes"
                    i["download_status"] = i.get("download_status") or "downloaded"
                    i["extraction_status"] = "extracted"
    write_csv(EXP_DIR / "new_company_report_inventory.csv", inventory)

    # industry coverage matrix
    by_ind = defaultdict(list)
    for r in catalog_rows:
        by_ind[r["industry"]].append(r)
    matrix = []
    for industry, rows in sorted(by_ind.items()):
        added = [r for r in rows if r["successfully_added"] == "yes"]
        matrix.append(
            {
                "industry": industry,
                "researched_companies": len(rows),
                "companies_with_openable_pdfs": sum(1 for r in rows if r["years_collected"]),
                "successfully_added_companies": len(added),
                "symbols_added": ";".join(r["company_symbol"] for r in added),
                "symbols_not_yet_added": ";".join(
                    r["company_symbol"] for r in rows if r["successfully_added"] != "yes"
                ),
            }
        )
    for x in catalog.get("researched_not_selected_or_blocked", []):
        if x["industry"] not in by_ind:
            matrix.append(
                {
                    "industry": x["industry"],
                    "researched_companies": 1,
                    "companies_with_openable_pdfs": 0,
                    "successfully_added_companies": 0,
                    "symbols_added": "",
                    "symbols_not_yet_added": x["ticker"],
                }
            )
    # dedupe blocked industries
    seen = set()
    matrix2 = []
    for m in matrix:
        if m["industry"] in seen and not m["symbols_added"] and m["successfully_added_companies"] == 0:
            # merge symbols
            prev = next(x for x in matrix2 if x["industry"] == m["industry"])
            prev["researched_companies"] = int(prev["researched_companies"]) + 1
            if m["symbols_not_yet_added"]:
                prev["symbols_not_yet_added"] = ";".join(
                    filter(
                        None,
                        [prev.get("symbols_not_yet_added", ""), m["symbols_not_yet_added"]],
                    )
                )
            continue
        seen.add(m["industry"])
        matrix2.append(m)
    write_csv(EXP_DIR / "industry_coverage_matrix.csv", matrix2)

    # taxonomy already exists from prior run; rewrite to be safe
    from run_phase12a_expansion import INDUSTRY_TAXONOMY  # noqa: WPS433

    tax_rows = []
    for industry, spec in INDUSTRY_TAXONOMY.items():
        for status, key in (
            ("applicable", "applicable"),
            ("shared_usable", "shared_usable"),
            ("non_applicable", "non_applicable"),
            ("often_missing", "often_missing"),
        ):
            for ind in spec.get(key, []):
                tax_rows.append(
                    {
                        "industry": industry,
                        "indicator": ind,
                        "applicability": (
                            "applicable_but_often_undisclosed"
                            if status == "often_missing"
                            else status
                        ),
                        "treat_as_missing_if_absent": "no" if status == "non_applicable" else "yes",
                    }
                )
    write_csv(EXP_DIR / "industry_indicator_taxonomy.csv", tax_rows)

    # Expanded merge
    hashes = {n: sha256_file(PHASE6 / n) for n in ["companies.csv", "financial_observations.csv", "financial_ratios.csv"]}
    base_cos = read_csv(PHASE6 / "companies.csv")
    base_obs = read_csv(PHASE6 / "financial_observations.csv")
    base_ratios = read_csv(PHASE6 / "financial_ratios.csv")
    sectors = Counter(c["sector"] for c in base_cos)
    if sectors.get("cement", 0) != 10 or sectors.get("textile", 0) != 10:
        raise SystemExit(f"BASELINE DISCREPANCY: {dict(sectors)}")

    added = [r for r in catalog_rows if r["successfully_added"] == "yes"]
    expanded_companies = []
    for c in base_cos:
        expanded_companies.append({**c, "dataset_source": "phase6_baseline", "industry": c["sector"]})
    for r in added:
        expanded_companies.append(
            {
                "company_id": r["company_symbol"],
                "ticker": r["company_symbol"],
                "company_name": r["company_name"],
                "sector": r["industry"],
                "peer_sector": r["industry"],
                "industry": r["industry"],
                "official_website": r["official_website"],
                "psx_company_url": r["psx_company_url"],
                "sample_status": "expansion_12a",
                "annual_years_collected": r["years_collected"],
                "missing_annual_years": "",
                "local_pdf_count": len([y for y in r["years_collected"].split(";") if y]),
                "years_with_observations": r["years_with_usable_observations"],
                "observation_count": r["usable_observation_count"],
                "notes": r["notes"],
                "dataset_source": "phase12a_expansion",
            }
        )

    for o in base_obs:
        o["dataset_source"] = "phase6_baseline"
    # only include successfully added tickers' converted observations
    added_set = {r["company_symbol"] for r in added}
    new_p6 = [o for o in p6_style_new if o["ticker"] in added_set]
    unified_obs = base_obs + new_p6

    for r in base_ratios:
        r["dataset_source"] = "phase6_baseline"
    new_ratios = compute_ratios_phase6_style(new_p6)
    unified_ratios = base_ratios + new_ratios

    # temporal
    rev = {}
    for o in unified_obs:
        if not usable_analysis(o):
            continue
        if (o.get("standardized_metric_name") or "") != "revenue":
            continue
        key = (o["ticker"], o.get("reporting_basis") or "unconsolidated", int(o["financial_year"]))
        rev[key] = float(o["analysis_value_pkr"])
    temporal = []
    for (ticker, basis, year), val in sorted(rev.items()):
        prev = rev.get((ticker, basis, year - 1))
        if not prev:
            continue
        sector = next((c["sector"] for c in expanded_companies if c["ticker"] == ticker), "")
        temporal.append(
            {
                "ticker": ticker,
                "sector": sector,
                "statement_basis": basis,
                "reporting_year": year,
                "metric_name": "revenue_yoy_growth",
                "metric_value": (val - prev) / abs(prev),
                "current_value": val,
                "prior_value": prev,
            }
        )

    peer_cells, peer_cos, n_cells = peer_eligibility(unified_obs)
    provenance = []
    for i in inventory:
        if i.get("pdf_openable") == "yes":
            provenance.append(
                {
                    "ticker": i["company_symbol"],
                    "year": i["financial_year"],
                    "source_url": i.get("source_url", ""),
                    "pdf_path": i.get("pdf_path", ""),
                    "sha256": i.get("sha256", ""),
                    "download_status": i.get("download_status", ""),
                    "dataset_source": "phase12a_expansion",
                }
            )

    EXPANDED_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(EXPANDED_DIR / "companies.csv", expanded_companies)
    # unified obs may have varying keys
    obs_fields = list(unified_obs[0].keys())
    write_csv(EXPANDED_DIR / "financial_observations.csv", unified_obs, obs_fields)
    write_csv(EXPANDED_DIR / "financial_ratios.csv", unified_ratios)
    write_csv(EXPANDED_DIR / "temporal_metrics.csv", temporal)
    write_csv(EXPANDED_DIR / "peer_groups.csv", peer_cells)
    write_csv(EXPANDED_DIR / "peer_eligibility_by_company.csv", peer_cos)
    write_csv(EXPANDED_DIR / "source_provenance.csv", provenance)
    (EXPANDED_DIR / "phase6_integrity_hashes.json").write_text(
        json.dumps({"captured_at": utc_now(), "hashes": hashes}, indent=2), encoding="utf-8"
    )

    def cos_with_3plus(obs: list[dict]) -> int:
        years_by = defaultdict(set)
        for o in obs:
            if usable_analysis(o):
                years_by[o["ticker"]].add(int(o["financial_year"]))
        return sum(1 for ys in years_by.values() if consecutive_years(list(ys)) >= 3)

    new_openable = sum(1 for i in inventory if i.get("pdf_openable") == "yes")
    other_inds = sorted({r["industry"] for r in added})
    peer_ready_exp = sum(1 for r in peer_cos if r["peer_eligible"] == "yes")
    comparison = [
        {"metric": "Cement companies", "existing": 10, "expanded": sum(1 for c in expanded_companies if c["sector"] == "cement")},
        {"metric": "Textile companies", "existing": 10, "expanded": sum(1 for c in expanded_companies if c["sector"] == "textile")},
        {"metric": "Other industry domains", "existing": 0, "expanded": len(other_inds)},
        {"metric": "Total companies", "existing": 20, "expanded": len(expanded_companies)},
        {
            "metric": "Annual reports (PDF count)",
            "existing": sum(int(c.get("local_pdf_count") or 0) for c in base_cos),
            "expanded": sum(int(c.get("local_pdf_count") or 0) for c in base_cos) + new_openable,
        },
        {"metric": "Financial observations", "existing": 6209, "expanded": len(unified_obs)},
        {
            "metric": "Companies with 3+ consecutive years",
            "existing": cos_with_3plus(base_obs),
            "expanded": cos_with_3plus(unified_obs),
        },
        {"metric": "Peer-eligible companies", "existing": 13, "expanded": peer_ready_exp},
        {"metric": "Eligible peer cells", "existing": 17, "expanded": n_cells},
    ]
    write_csv(EXPANDED_DIR / "coverage_comparison.csv", comparison)

    for name, prev in hashes.items():
        if sha256_file(PHASE6 / name) != prev:
            raise SystemExit(f"INTEGRITY FAILURE: {name}")

    # quality report
    not_added = [r for r in catalog_rows if r["successfully_added"] != "yes"]
    lines = [
        "# Phase 12A Expansion Quality Report",
        "",
        f"- Generated (UTC): `{utc_now()}`",
        "- Phase 4–6 canonical files: **unchanged** (hashes in `data/processed/expanded/phase6_integrity_hashes.json`).",
        "- Baseline lock verified: **10 cement + 10 textile** preserved.",
        "",
        "## Successfully added companies",
        "",
        f"- Count: **{len(added)}**",
        f"- Symbols: `{', '.join(r['company_symbol'] for r in added)}`",
        f"- Industries: `{', '.join(other_inds)}`",
        "",
        "## Not yet successfully added (collected or researched)",
        "",
    ]
    for r in not_added:
        lines.append(
            f"- `{r['company_symbol']}` usable={r['usable_observation_count']} years={r['years_with_usable_observations'] or 'none'}"
        )
    for x in catalog.get("researched_not_selected_or_blocked", []):
        lines.append(f"- `{x['ticker']}` ({x['industry']}): {x['reason']}")
    lines.extend(
        [
            "",
            "## Coverage comparison",
            "",
            "| Metric | Existing | Expanded |",
            "| --- | ---: | ---: |",
        ]
    )
    for row in comparison:
        lines.append(f"| {row['metric']} | {row['existing']} | {row['expanded']} |")
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Units for several new reports were inferred from original PDF statement-page wording via `detect_unit` (evidence recorded in observation notes).",
            "- ANL FY2023–FY2025 re-extraction produced 0 observations with the current page-finder; gap remains noted.",
            "- ADMM still has no PDFs; ILP/LUCK unit_unknown unchanged in Phase 6.",
            "- Banking and OGDC/PPL deferred (statement specialization / WAF).",
            "",
        ]
    )
    text = "\n".join(lines)
    (EXP_DIR / "expansion_quality_report.md").write_text(text, encoding="utf-8")
    (EXPANDED_DIR / "expansion_quality_report.md").write_text(text, encoding="utf-8")

    print("Added:", [r["company_symbol"] for r in added])
    print("Comparison:", comparison)
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
