#!/usr/bin/env python3
"""
Phase 11A coverage validation — read-only checks; does not modify data.
Fails (exit 1) on critical inconsistencies.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHASE6 = ROOT / "data" / "processed" / "phase6"
PHASE7 = ROOT / "data" / "processed" / "phase7"
PHASE11 = ROOT / "data" / "processed" / "phase11"
TARGET = {2021, 2022, 2023, 2024, 2025}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_years(text: str) -> set[int]:
    out: set[int] = set()
    for part in (text or "").replace(",", ";").split(";"):
        part = part.strip()
        if part.isdigit():
            out.add(int(part))
    return out


def main() -> int:
    passed: list[str] = []
    failed: list[str] = []
    warnings: list[str] = []
    unresolved: list[str] = []

    def ok(msg: str) -> None:
        passed.append(msg)

    def fail(msg: str) -> None:
        failed.append(msg)

    def warn(msg: str) -> None:
        warnings.append(msg)

    meta_path = PHASE11 / "company_coverage_metadata.csv"
    year_path = PHASE11 / "company_year_coverage.csv"
    if not meta_path.exists() or not year_path.exists():
        print("FAIL: phase11 coverage CSVs missing — run scripts/build_phase11_coverage.py")
        return 1

    meta = read_csv(meta_path)
    years = read_csv(year_path)
    companies = read_csv(PHASE6 / "companies.csv")
    observations = read_csv(PHASE6 / "financial_observations.csv")
    ratios = read_csv(PHASE6 / "financial_ratios.csv")
    p7 = read_csv(PHASE7 / "peer_anomaly_results.csv")

    # 1. Unique company count
    ids = [r["company_id"] for r in meta]
    if len(ids) != len(set(ids)):
        fail(f"Duplicate company_id in metadata: {Counter(ids)}")
    else:
        ok(f"Unique company_id count={len(ids)}")

    # 2. Tickers
    tickers = [r["ticker"] for r in meta]
    if len(tickers) != len(set(tickers)):
        fail(f"Duplicate tickers: {Counter(tickers)}")
    else:
        ok(f"Unique ticker count={len(tickers)}")

    if set(ids) != {c["company_id"] for c in companies}:
        fail("Metadata company set != phase6 companies.csv set")
    else:
        ok("Metadata company set matches phase6 catalog")

    # Catalog size
    if len(meta) != 20:
        warn(f"Catalog size is {len(meta)}, expected research target 20")
    else:
        ok("Catalog contains 20 companies")

    # 3–5. Years / ANL / completeness
    anl = next(r for r in meta if r["company_id"] == "ANL")
    anl_years = parse_years(anl["available_financial_years"])
    if anl["complete_fy2021_2025"] == "yes":
        fail("ANL marked complete_fy2021_2025=yes but must be no given partial observation years")
    else:
        ok("ANL complete_fy2021_2025=no")
    if anl_years != {2021, 2022}:
        # allow if probe wrong — verify against observations
        obs_anl = {
            int(r["financial_year"])
            for r in observations
            if r["company_id"] == "ANL" and r.get("period_designation") == "current"
        }
        if anl_years != obs_anl:
            fail(f"ANL metadata years {anl_years} != observation years {obs_anl}")
        else:
            ok(f"ANL available years={sorted(anl_years)} match observations")
    else:
        ok("ANL available years={2021,2022}")

    for r in meta:
        years_have = parse_years(r["available_financial_years"])
        avail_pkr_years = parse_years(r.get("available_absolute_pkr_years", ""))
        missing = parse_years(r["missing_financial_years"])
        if r["complete_fy2021_2025"] == "yes":
            if avail_pkr_years != TARGET:
                fail(
                    f"{r['company_id']} labelled complete but available_absolute_pkr_years="
                    f"{sorted(avail_pkr_years)}"
                )
            if parse_years(r.get("missing_available_pkr_years", "")):
                fail(
                    f"{r['company_id']} labelled complete but missing_available_pkr_years "
                    f"non-empty"
                )
        else:
            # Not complete iff absolute-PKR years are not the full target set
            if avail_pkr_years == TARGET:
                fail(
                    f"{r['company_id']} has all target absolute-PKR years "
                    "but complete_fy2021_2025=no"
                )
        # ILP/LUCK must not be complete if only unit_unknown
        if r["company_id"] in {"ILP", "LUCK"} and r["complete_fy2021_2025"] == "yes":
            fail(f"{r['company_id']} must not be complete_fy2021_2025 under unit_unknown-only data")

    ok("Completeness labels checked against year sets")

    # First/last inference trap: company with only endpoints
    for r in meta:
        ys = parse_years(r["available_financial_years"])
        if not ys:
            continue
        if min(ys) == 2021 and max(ys) == 2025 and ys != TARGET:
            if r["complete_fy2021_2025"] == "yes":
                fail(f"{r['company_id']} first/last span 2021-2025 but gaps exist and marked complete")
            else:
                ok(f"{r['company_id']} has endpoint span with gaps correctly not complete")

    # 6–7. Report vs processed
    for r in meta:
        rc = int(r["report_count"] or 0)
        pc = int(r["processed_report_count"] or 0)
        if pc > rc and r["company_id"] != "ADMM":
            # processed years cannot exceed reports if reports known; warn if catalog undercounts
            warn(f"{r['company_id']}: processed_report_count {pc} > report_count {rc}")
        if pc > 0 and int(r["observation_count_total"]) == 0:
            fail(f"{r['company_id']}: processed_report_count>0 but observation_count_total=0")
    ok("Report vs processed consistency checked")

    # 8. Company-year observation coverage vs source
    obs_cy = {
        (r["company_id"], str(r["financial_year"]))
        for r in observations
        if r.get("period_designation") == "current"
    }
    for r in years:
        key = (r["company_id"], r["financial_year"])
        has = key in obs_cy
        flagged = r["observations_available"] == "yes"
        if has != flagged:
            fail(f"Year coverage mismatch {key}: obs={has} meta={flagged}")
        if r["complete_fy2021_2025"] if False else False:
            pass
        # complete status cannot apply at year level incorrectly claiming missing
        if r["coverage_status"] == "complete" and r["observations_available"] != "yes":
            fail(f"{key} coverage_status=complete without observations")
    ok("Company-year observation flags match Phase6 current observations")

    # Completeness requires available PKR observations each target year
    for r in meta:
        if r["complete_fy2021_2025"] != "yes":
            continue
        for y in TARGET:
            yr = next(
                x
                for x in years
                if x["company_id"] == r["company_id"] and x["financial_year"] == str(y)
            )
            if int(yr.get("available_pkr_observation_count") or 0) < 1:
                fail(
                    f"{r['company_id']} complete_fy2021_2025=yes but FY{y} "
                    "available_pkr_observation_count=0"
                )
    ok("No complete_fy label without absolute-PKR observations in each target year")

    # 9. Ratio availability vs source
    ratio_counts = Counter(
        r["company_id"]
        for r in ratios
        if r.get("calculation_status") == "available"
        and r.get("period_designation") == "current"
    )
    for r in meta:
        claimed = int(r["available_ratio_count"] or 0)
        actual = ratio_counts.get(r["company_id"], 0)
        if claimed != actual:
            fail(
                f"{r['company_id']} available_ratio_count={claimed} != source {actual}"
            )
    ok("Available ratio counts match Phase6 ratios")

    # 10–11. Phase7 participation
    p7_cos = {r["company_id"] for r in p7}
    for r in meta:
        part = r["primary_phase7_participant"] == "yes"
        in_p7 = r["company_id"] in p7_cos
        if part != in_p7:
            fail(
                f"{r['company_id']} primary_phase7_participant={part} but in_results={in_p7}"
            )
        if not part and not (r.get("exclusion_reason") or "").strip():
            # companies not in P7 must have exclusion reason
            fail(f"{r['company_id']} not in Phase7 but exclusion_reason blank")
        if part and r["peer_eligible"] != "yes":
            warn(
                f"{r['company_id']} in Phase7 but peer_eligible={r['peer_eligible']}"
            )
    if len(p7_cos) != 14:
        warn(f"Phase7 unique companies={len(p7_cos)} (documented primary was 14)")
    else:
        ok("Phase7 unique participating companies=14")
    ok("Phase7 participation flags match peer_anomaly_results.csv")

    # Specific companies
    for cid, needle in [
        ("DGKC", "peer_group_size_insufficient"),
        ("MLCF", "peer_group_size_insufficient"),
        ("LUCK", "zero_available_ratios"),
        ("ILP", "zero_available_ratios"),
        ("ADMM", "no_local_pdfs"),
    ]:
        row = next(r for r in meta if r["company_id"] == cid)
        if row["primary_phase7_participant"] == "yes":
            fail(f"{cid} unexpectedly marked Phase7 participant")
        if needle not in row["exclusion_reason"]:
            fail(f"{cid} exclusion_reason missing '{needle}': {row['exclusion_reason']}")
        else:
            ok(f"{cid} exclusion documented: {row['exclusion_reason']}")

    # 12. Integrity hashes still match if pre file exists
    pre = PHASE11 / "pre_phase11_source_integrity_hashes.csv"
    if pre.exists():
        for row in read_csv(pre):
            path = ROOT / row["path"]
            digest = sha256(path)
            if digest != row["sha256"]:
                fail(f"Source hash changed: {row['path']}")
            else:
                pass
        ok("Pre-Phase11 source integrity hashes unchanged for monitored files")
    else:
        unresolved.append("pre_phase11_source_integrity_hashes.csv missing")

    # Legacy misleading status warning
    legacy_wrong = [
        r["company_id"]
        for r in meta
        if r.get("legacy_phase6_sample_status") == "complete_fy2021_2025"
        and r["complete_fy2021_2025"] != "yes"
    ]
    if legacy_wrong:
        warn(
            "phase6/companies.csv legacy sample_status overstates completeness for: "
            + ",".join(legacy_wrong)
            + " — preserved historically; Phase11 metadata is authoritative"
        )

    # Write report
    lines = [
        "# Phase 11A Coverage Validation Report",
        "",
        f"Generated (UTC): `{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}`",
        "",
        "## Summary",
        "",
        f"- Passed: **{len(passed)}**",
        f"- Failed: **{len(failed)}**",
        f"- Warnings: **{len(warnings)}**",
        f"- Unresolved: **{len(unresolved)}**",
        "",
        "## Passed checks",
        "",
    ]
    for m in passed:
        lines.append(f"- PASS: {m}")
    lines.extend(["", "## Failed checks", ""])
    if failed:
        for m in failed:
            lines.append(f"- FAIL: {m}")
    else:
        lines.append("- None")
    lines.extend(["", "## Warnings", ""])
    if warnings:
        for m in warnings:
            lines.append(f"- WARN: {m}")
    else:
        lines.append("- None")
    lines.extend(["", "## Unresolved", ""])
    if unresolved:
        for m in unresolved:
            lines.append(f"- {m}")
    else:
        lines.append("- None")
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Validation does not modify Phase 4–10 experimental outputs or observation values.",
            "- `data/processed/phase11/company_coverage_metadata.csv` is the corrected coverage authority.",
            "- Legacy `phase6/companies.csv` `sample_status` values are retained as historical artefacts.",
            "",
        ]
    )
    report_path = PHASE11 / "coverage_validation_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(report_path)
    print(f"passed={len(passed)} failed={len(failed)} warnings={len(warnings)}")
    for m in failed:
        print("FAIL:", m)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
