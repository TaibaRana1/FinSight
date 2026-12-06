"""
Phase 17A — Detector-specific gate review for ILP and LUCK.

READ-ONLY over Phases 4–16. Writes only under phase17_experimental_evaluation/.
Does not invent eligibility rules; applies Phase 12B/13/14 requirements to Stage B data.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phase14.basis import harmonize_basis_for_peer_key  # noqa: E402

STAGE_B = ROOT / "data/processed/phase15_dataset_remediation/stage_b"
VERIFY = ROOT / "data/processed/phase15_dataset_remediation/stage_b_verification"
PHASE16 = ROOT / "data/processed/phase16_readiness"
EXPANDED = ROOT / "data/processed/expanded"
CANONICAL = ROOT / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv"
OUT = ROOT / "data/processed/phase17_experimental_evaluation"

TARGETS = ("ILP", "LUCK")
DETECTORS = ("peer_relative", "cross_statement", "historical", "evidence")
TARGET_YEARS = (2021, 2022, 2023, 2024, 2025)

# Canonical Audit A cross pairs (Phase 12B freeze)
CROSS_PAIRS = (
    ("profit_after_tax", "operating_cash_flow", "pat_vs_ocf"),
    ("revenue", "gross_profit", "revenue_vs_gross_profit"),
    ("revenue", "operating_profit", "revenue_vs_operating_profit"),
    ("total_assets", "total_liabilities", "assets_vs_liabilities"),
    ("total_liabilities", "equity", "liabilities_vs_equity"),
    ("current_assets", "current_liabilities", "ca_vs_cl"),
    ("long_term_borrowings", "finance_cost", "borrowings_vs_finance_cost"),
    ("short_term_borrowings", "finance_cost", "st_borrowings_vs_finance_cost"),
)

MIN_PEER = 3
MIN_COMMON = 3
MIN_HIST_PARTICIPATE = 2
PRIMARY_N = 4


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = []
    seen: set[str] = set()
    for r in rows:
        for k in r:
            if k not in seen:
                fields.append(k)
                seen.add(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def peer_industry(co: dict[str, str]) -> str:
    sector = (co.get("sector") or co.get("industry") or "").strip()
    peer = (co.get("peer_sector") or "").strip()
    if sector == "textile" or peer == "textile_composite":
        return "textile"
    if sector == "cement" or peer == "cement":
        return "cement"
    return sector or peer or "unknown"


def analysis_value(row: dict[str, str]) -> str:
    rem = (row.get("remediation_analysis_value_pkr") or "").strip()
    return rem if rem else (row.get("analysis_value_pkr") or "").strip()


def availability(row: dict[str, str]) -> str:
    rem = (row.get("remediation_availability_status") or "").strip()
    return rem if rem else (row.get("availability_status") or "").strip()


def is_usable(row: dict[str, str]) -> bool:
    if row.get("period_designation") != "current":
        return False
    if (row.get("quarantine_flag") or "").lower() == "yes":
        return False
    if row.get("remediation_status") in {
        "quarantined_note_reference",
        "quarantined_column_misalign",
    }:
        return False
    if availability(row) != "available":
        return False
    val = analysis_value(row)
    if not val or val == "None":
        return False
    return (row.get("currency") or "PKR").strip() == "PKR"


def longest_consecutive(years: set[int]) -> int:
    if not years:
        return 0
    ys = sorted(years)
    best = run = 1
    for i in range(1, len(ys)):
        if ys[i] == ys[i - 1] + 1:
            run += 1
            best = max(best, run)
        else:
            run = 1
    return best


def participate_class(cls: str) -> bool:
    return cls in {"Ready", "Partially Ready"}


def main() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    checks: list[dict[str, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check_id": name, "status": "pass" if ok else "fail", "detail": detail})

    obs = read_csv(STAGE_B / "corrected_observations.csv")
    cos = read_csv(EXPANDED / "companies.csv")
    for c in cos:
        c["_industry"] = peer_industry(c)
    co_by_id = {c["company_id"]: c for c in cos}
    canonical = {r["company_id"]: r for r in read_csv(CANONICAL)}
    quarantine = read_csv(STAGE_B / "luck_misextraction_quarantine.csv")
    corr_verify = read_csv(VERIFY / "correction_verification.csv")
    q_verify = read_csv(VERIFY / "quarantine_verification.csv")
    vsum = json.loads((VERIFY / "validation_summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((STAGE_B / "remediation_manifest.json").read_text(encoding="utf-8"))
    p16 = {r["company_id"]: r for r in read_csv(PHASE16 / "company_readiness.csv")}

    add("stage_b_verified_safe", vsum.get("recommendation") == "SAFE_FOR_SUBSEQUENT_EXPERIMENTS", str(vsum.get("recommendation")))
    add(
        "expanded_obs_unchanged",
        sha256(EXPANDED / "financial_observations.csv")
        == manifest["inputs"]["expanded_observations"]["sha256"],
        "sha256",
    )

    # Build usable index for all companies (needed for peer groups)
    usable_idx: dict[tuple[str, int, str, str], dict[str, str]] = {}
    for r in obs:
        if not is_usable(r):
            continue
        try:
            y = int(float(r["financial_year"]))
        except (TypeError, ValueError):
            continue
        metric = r.get("standardized_metric_name") or ""
        basis = (r.get("reporting_basis") or "").strip()
        cid = r["company_id"]
        if not metric or not basis:
            continue
        key = (cid, y, basis, metric)
        prev = usable_idx.get(key)
        if prev is None or r.get("is_phase15_rebind_row") == "yes":
            usable_idx[key] = r

    cell_harm: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    for (c, y, b, m), _ in usable_idx.items():
        cell_harm[(c, y, harmonize_basis_for_peer_key(b))].add(m)

    # Peer eligible cells (harmonized) — existing Phase 14 grouping + Phase 12B cell rules
    elig_cells: dict[str, list[tuple[int, str]]] = defaultdict(list)
    peer_cell_detail: list[dict] = []
    for industry in sorted({c["_industry"] for c in cos}):
        sector_cos = [c["company_id"] for c in cos if c["_industry"] == industry]
        bases = sorted({b for (_c, _y, b) in cell_harm if _c in sector_cos})
        for y in TARGET_YEARS:
            for basis in bases:
                cands = [
                    cid
                    for cid in sector_cos
                    if len(cell_harm.get((cid, y, basis), set())) >= MIN_COMMON
                ]
                eligible: list[str] = []
                if len(sector_cos) >= MIN_PEER and len(cands) >= MIN_PEER:
                    for cid in cands:
                        mets = cell_harm[(cid, y, basis)]
                        peers_ok = [
                            p
                            for p in cands
                            if p != cid
                            and len(mets & cell_harm.get((p, y, basis), set())) >= MIN_COMMON
                        ]
                        if len(peers_ok) + 1 >= MIN_PEER:
                            eligible.append(cid)
                    if len(eligible) < MIN_PEER:
                        eligible = []
                track = ""
                if len(eligible) >= PRIMARY_N:
                    track = "primary_n4"
                elif len(eligible) == MIN_PEER:
                    track = "extended_n3"
                peer_cell_detail.append(
                    {
                        "industry": industry,
                        "year": str(y),
                        "basis": basis,
                        "eligible": ";".join(sorted(eligible)),
                        "n": str(len(eligible)),
                        "track": track,
                    }
                )
                for cid in eligible:
                    elig_cells[cid].append((y, basis))

    # LUCK safeguards
    q_ids = {q["observation_id"] for q in quarantine}
    luck_q = [q for q in quarantine if q["company_id"] == "LUCK"]
    note_rev = [
        q
        for q in luck_q
        if q.get("metric") == "revenue" and "note_reference" in (q.get("quarantine_reason") or "")
    ]
    luck_usable_q = [
        r for r in obs if r["observation_id"] in q_ids and r["company_id"] == "LUCK" and is_usable(r)
    ]
    note_311_analytic = [
        r
        for r in obs
        if r["company_id"] == "LUCK"
        and (r.get("original_value_text") or "").strip() == "31.1"
        and r.get("is_phase15_rebind_row") != "yes"
        and is_usable(r)
    ]
    # Frozen expanded must not reintroduce 31.1 as available
    frozen_obs = read_csv(EXPANDED / "financial_observations.csv")
    frozen_311_available = [
        r
        for r in frozen_obs
        if r["company_id"] == "LUCK"
        and (r.get("original_value_text") or "").strip() == "31.1"
        and r.get("availability_status") == "available"
    ]
    luck_safeguards_ok = (
        len(luck_q) == 18
        and len(note_rev) == 4
        and not luck_usable_q
        and not note_311_analytic
        and not frozen_311_available
    )
    add("luck_quarantine_18", len(luck_q) == 18, str(len(luck_q)))
    add("luck_revenue_note_quarantines_4", len(note_rev) == 4, str(len(note_rev)))
    add("luck_quarantine_not_usable", not luck_usable_q, str(len(luck_usable_q)))
    add("luck_31_1_not_analytic", not note_311_analytic, str(len(note_311_analytic)))
    add("frozen_expanded_31_1_not_available", not frozen_311_available, str(len(frozen_311_available)))

    # ILP correction verification
    ilp_corr = [r for r in corr_verify if r["company_id"] == "ILP" and r["correction_type"] == "unit_thousand"]
    ilp_verified = all(r.get("independent_verdict") == "VERIFIED" for r in ilp_corr)
    add("ilp_corrections_310_verified", len(ilp_corr) == 310 and ilp_verified, f"n={len(ilp_corr)}")

    # Evidence provenance helper
    def evidence_ok(row: dict[str, str]) -> bool:
        return all(
            [
                str(row.get("source_pdf_relative_path") or "").strip(),
                str(row.get("source_pdf_page_number") or "").strip(),
                str(row.get("standardized_metric_name") or "").strip(),
                str(row.get("original_value_text") or "").strip(),
                str(row.get("financial_year") or "").strip(),
                str(row.get("reporting_basis") or "").strip(),
            ]
        )

    decisions: list[dict] = []
    evidence_rows: list[dict] = []
    comparison_rows: list[dict] = []
    promote_count = 0

    existing_rules_text = {
        "peer_relative": (
            "Phase12B/14: same industry; never mix consol vs standalone; "
            "separate|unconsolidated→standalone for grouping; "
            "eligible cell requires ≥3 issuers with ≥3 pairwise-common indicators; "
            "Ready if ≥2 eligible cells across ≥2 years; Partial if ≥1 cell; "
            "participate if Ready|Partial; primary scoring n≥4; extended n=3 multi-method"
        ),
        "cross_statement": (
            "Phase12B freeze Audit A pairs; same company-year-basis; "
            "Ready ≥6 testable pairs; Partial ≥1; participate if Ready|Partial; "
            "no indicator substitution"
        ),
        "historical": (
            "Phase12B: consecutive usable absolute-PKR years; "
            "Ready ≥3; Partial =2; participate if Ready|Partial (≥2); "
            "missing years not zero; same reporting basis for YoY in detector"
        ),
        "evidence": (
            "Phase12B: ≥95% current rows fully traceable and ≥10 rows → Ready; "
            "≥70% → Partial; participate if Ready|Partial; "
            "does not require absolute-PKR analytic usability"
        ),
    }

    for cid in TARGETS:
        co = co_by_id[cid]
        industry = co["_industry"]
        frozen = canonical[cid]
        rows = [r for r in obs if r["company_id"] == cid]
        usable = [r for r in rows if is_usable(r)]
        years = {int(float(r["financial_year"])) for r in usable}
        consec = longest_consecutive(years)
        bases = sorted({r.get("reporting_basis") or "" for r in usable if r.get("reporting_basis")})

        # Duplicate analytic keys
        keys = defaultdict(list)
        for r in usable:
            k = (
                r["company_id"],
                r.get("financial_year"),
                r.get("reporting_basis"),
                r.get("standardized_metric_name"),
            )
            keys[k].append(r["observation_id"])
        dup_keys = {k: v for k, v in keys.items() if len(v) > 1}

        # Metrics by year-basis
        mets_yb: dict[tuple[int, str], set[str]] = defaultdict(set)
        for r in usable:
            y = int(float(r["financial_year"]))
            mets_yb[(y, r["reporting_basis"])].add(r["standardized_metric_name"])

        # Cross pairs
        testable = []
        for y in TARGET_YEARS:
            for b in {bb for (yy, bb) in mets_yb if yy == y}:
                mets = mets_yb[(y, b)]
                for a, bm, pid in CROSS_PAIRS:
                    if a in mets and bm in mets:
                        testable.append(f"{y}|{b}|{pid}")
        n_pairs = len(testable)
        if n_pairs >= 6:
            cross_class = "Ready"
        elif n_pairs >= 1:
            cross_class = "Partially Ready"
        else:
            cross_class = "Not Ready"

        # Historical class
        if consec >= 3:
            hist_class = "Ready"
        elif consec >= 2:
            hist_class = "Partially Ready"
        else:
            hist_class = "Not Ready"

        # Peer class from elig_cells
        cells = elig_cells.get(cid, [])
        peer_years = sorted({y for y, _ in cells})
        if len(peer_years) >= 2 and len(cells) >= 2:
            peer_class = "Ready"
        elif cells:
            peer_class = "Partially Ready"
        elif years:
            peer_class = "Excluded"
        else:
            peer_class = "Not Ready"

        # Evidence class
        cur = [r for r in rows if r.get("period_designation") == "current"]
        ok_n = sum(1 for r in cur if evidence_ok(r))
        evid_pct = 100.0 * ok_n / len(cur) if cur else 0.0
        if evid_pct >= 95 and ok_n >= 10:
            evid_class = "Ready"
        elif evid_pct >= 70:
            evid_class = "Partially Ready"
        else:
            evid_class = "Not Ready"

        # Supporting obs samples
        sample_obs = usable[:8]
        for r in sample_obs:
            evidence_rows.append(
                {
                    "company_id": cid,
                    "observation_id": r["observation_id"],
                    "metric": r.get("standardized_metric_name"),
                    "financial_year": r.get("financial_year"),
                    "reporting_basis": r.get("reporting_basis"),
                    "analysis_value_pkr": analysis_value(r),
                    "pdf": r.get("source_pdf_relative_path"),
                    "page": r.get("source_pdf_page_number"),
                    "remediation_status": r.get("remediation_status"),
                    "quarantine_flag": r.get("quarantine_flag"),
                    "evidence_fields_ok": "yes" if evidence_ok(r) else "no",
                }
            )

        # Per-detector decisions
        for det in DETECTORS:
            frozen_yes = {
                "peer_relative": (frozen.get("participate_peer_relative") or "").lower() == "yes",
                "cross_statement": (frozen.get("participate_cross_statement") or "").lower() == "yes",
                "historical": (frozen.get("participate_historical") or "").lower() == "yes",
                "evidence": (frozen.get("participate_evidence_explanations") or "").lower() == "yes",
            }[det]

            satisfied: list[str] = []
            failed: list[str] = []
            missing: list[str] = []

            if det == "peer_relative":
                reqs_ok = participate_class(peer_class) and not dup_keys and bool(years)
                if cid == "LUCK" and not luck_safeguards_ok:
                    failed.append("luck_safeguards_failed")
                    reqs_ok = False
                if industry not in {"cement", "textile"} and len([c for c in cos if c["_industry"] == industry]) < 3:
                    failed.append("industry_below_min_peer_pool")
                    reqs_ok = False
                if peer_class in {"Ready", "Partially Ready"}:
                    satisfied.append(f"peer_class={peer_class}")
                    satisfied.append(f"eligible_harmonized_cells={len(cells)}")
                    satisfied.append(f"industry={industry}")
                else:
                    failed.append(f"peer_class={peer_class}")
                if not years:
                    failed.append("no_usable_years")
                if dup_keys:
                    failed.append(f"duplicate_analytic_keys={len(dup_keys)}")
                # Check at least one primary or extended cell includes company
                in_primary = any(
                    cid in (r["eligible"].split(";") if r["eligible"] else [])
                    and r["track"] == "primary_n4"
                    for r in peer_cell_detail
                )
                in_ext = any(
                    cid in (r["eligible"].split(";") if r["eligible"] else [])
                    and r["track"] == "extended_n3"
                    for r in peer_cell_detail
                )
                if in_primary:
                    satisfied.append("appears_in_primary_n4_cell")
                elif in_ext:
                    satisfied.append("appears_in_extended_n3_cell_only")
                else:
                    # may still have cells from pairwise logic counted in elig_cells
                    if cells:
                        satisfied.append("eligible_cells_present_see_detail")
                    else:
                        failed.append("not_in_any_eligible_peer_cell")
                        reqs_ok = False

                if frozen_yes:
                    decision = "DO_NOT_PROMOTE"
                    explain = "Already frozen participate_peer_relative=yes; no additional promotion."
                elif reqs_ok:
                    decision = "PROMOTE"
                    explain = (
                        "Meets existing Phase12B/14 peer participation requirements on Stage B data "
                        "(eligible harmonized peer cells; quarantines excluded)."
                    )
                else:
                    decision = "DO_NOT_PROMOTE" if failed else "INSUFFICIENT_EVIDENCE"
                    explain = "Does not meet existing peer participation requirements."

            elif det == "cross_statement":
                reqs_ok = participate_class(cross_class) and not dup_keys
                if cid == "LUCK" and not luck_safeguards_ok:
                    failed.append("luck_safeguards_failed")
                    reqs_ok = False
                if n_pairs >= 1:
                    satisfied.append(f"testable_pairs={n_pairs}")
                    satisfied.append(f"cross_class={cross_class}")
                else:
                    failed.append("testable_pairs=0")
                    missing.append("required_indicator_pairs_absent")
                # List missing pairs for first usable year/basis as diagnostic
                if usable:
                    y0 = min(years)
                    for b in bases:
                        mets = mets_yb.get((y0, b), set())
                        for a, bm, pid in CROSS_PAIRS:
                            if a not in mets or bm not in mets:
                                missing.append(f"missing_{pid}_at_{y0}_{b}")

                if frozen_yes:
                    decision = "DO_NOT_PROMOTE"
                    explain = "Already frozen participate_cross_statement=yes."
                elif reqs_ok:
                    decision = "PROMOTE"
                    explain = (
                        f"Meets existing cross-statement participation rule "
                        f"(testable_pairs={n_pairs}, class={cross_class}) on Stage B."
                    )
                else:
                    decision = "DO_NOT_PROMOTE"
                    explain = "Insufficient testable same-year/basis indicator pairs."

            elif det == "historical":
                reqs_ok = consec >= MIN_HIST_PARTICIPATE and not dup_keys
                if cid == "LUCK" and not luck_safeguards_ok:
                    failed.append("luck_safeguards_failed")
                    reqs_ok = False
                if consec >= MIN_HIST_PARTICIPATE:
                    satisfied.append(f"consecutive_usable_years={consec}")
                    satisfied.append(f"hist_class={hist_class}")
                    satisfied.append(f"years={';'.join(str(y) for y in sorted(years))}")
                else:
                    failed.append(f"consecutive_usable_years={consec}<{MIN_HIST_PARTICIPATE}")
                # Basis consistency note: detector requires same basis for YoY
                multi_basis_years = []
                for y in years:
                    bys = {b for (yy, b) in mets_yb if yy == y}
                    if len(bys) > 1:
                        multi_basis_years.append(str(y))
                if multi_basis_years:
                    satisfied.append(
                        "multiple_bases_present_per_year_but_detector_keeps_basis_separate:"
                        + ",".join(multi_basis_years)
                    )

                if frozen_yes:
                    decision = "DO_NOT_PROMOTE"
                    explain = "Already frozen participate_historical=yes."
                elif reqs_ok:
                    decision = "PROMOTE"
                    explain = (
                        f"Meets existing historical participation rule "
                        f"(consecutive usable years={consec} ≥ 2) on Stage B."
                    )
                else:
                    decision = "DO_NOT_PROMOTE"
                    explain = "Insufficient consecutive usable absolute-PKR years."

            else:  # evidence
                reqs_ok = participate_class(evid_class)
                if evid_class in {"Ready", "Partially Ready"}:
                    satisfied.append(f"evid_class={evid_class}")
                    satisfied.append(f"traceable_pct={evid_pct:.1f}")
                    satisfied.append(f"traceable_n={ok_n}")
                else:
                    failed.append(f"evid_class={evid_class}")
                if frozen_yes:
                    decision = "DO_NOT_PROMOTE"
                    explain = (
                        "Already frozen participate_evidence_explanations=yes; "
                        "no additional promotion (evidence gate already open)."
                    )
                elif reqs_ok:
                    decision = "PROMOTE"
                    explain = "Meets evidence participation thresholds on Stage B current rows."
                else:
                    decision = "INSUFFICIENT_EVIDENCE"
                    explain = "Evidence provenance below existing Ready/Partial thresholds."

            if decision == "PROMOTE":
                promote_count += 1

            # Supporting PDF refs
            pdf_refs = sorted(
                {
                    f"{r.get('source_pdf_relative_path')}#p{r.get('source_pdf_page_number')}"
                    for r in usable[:20]
                    if r.get("source_pdf_relative_path")
                }
            )

            decisions.append(
                {
                    "company_id": cid,
                    "detector": det,
                    "decision": decision,
                    "frozen_participate": "yes" if frozen_yes else "no",
                    "phase16_data_supports": p16[cid].get(
                        {
                            "peer_relative": "phase16_data_supports_peer",
                            "cross_statement": "phase16_data_supports_cross",
                            "historical": "phase16_data_supports_hist",
                            "evidence": "phase16_data_supports_evidence",
                        }[det]
                    ),
                    "existing_eligibility_requirements": existing_rules_text[det],
                    "requirements_satisfied": ";".join(satisfied) if satisfied else "",
                    "requirements_failed": ";".join(failed) if failed else "",
                    "missing_evidence_or_observations": ";".join(missing[:12]) if missing else "",
                    "usable_financial_years": ";".join(str(y) for y in sorted(years)),
                    "consecutive_usable_years": str(consec),
                    "reporting_bases": ";".join(bases),
                    "industry": industry,
                    "computed_readiness_class": {
                        "peer_relative": peer_class,
                        "cross_statement": cross_class,
                        "historical": hist_class,
                        "evidence": evid_class,
                    }[det],
                    "supporting_observation_ids_sample": ";".join(
                        r["observation_id"] for r in usable[:10]
                    ),
                    "supporting_pdf_refs_sample": ";".join(pdf_refs[:8]),
                    "explanation": explain,
                    "auto_promoted_globally": "no",
                }
            )

            comparison_rows.append(
                {
                    "company_id": cid,
                    "detector": det,
                    "frozen_participate": "yes" if frozen_yes else "no",
                    "phase16_data_supported": p16[cid].get(
                        {
                            "peer_relative": "phase16_data_supports_peer",
                            "cross_statement": "phase16_data_supports_cross",
                            "historical": "phase16_data_supports_hist",
                            "evidence": "phase16_data_supports_evidence",
                        }[det]
                    ),
                    "phase17_gate_decision": decision,
                    "distinction": (
                        "data_availability_alone_insufficient;"
                        "gate_decision_applies_existing_rules;"
                        "findings_not_implied"
                    ),
                }
            )

    # Write 17A artefacts
    write_csv(OUT / "company_gate_decisions.csv", decisions)
    write_csv(OUT / "gate_evidence.csv", evidence_rows)
    write_csv(OUT / "eligibility_comparison.csv", comparison_rows)
    write_csv(OUT / "validation_checks.csv", checks)
    write_csv(OUT / "peer_cell_detail_stage_b.csv", peer_cell_detail)

    limitations = f"""# Phase 17A Limitations

- Frozen expanded observations still contain ILP/LUCK as `unit_unknown`; experimental runs must use Stage B mapped analytics, not overwrite expanded CSV.
- Canonical `canonical_capability_readiness.csv` is **not** silently rewritten; promotions live only in Phase 17 experimental eligibility overlay.
- Evidence was already frozen-eligible for ILP/LUCK; Phase 17 does not re-promote evidence.
- Peer promotion uses Phase 14 harmonized standalone grouping; consolidated remains isolated.
- Extended n=3 cells remain separately classified; primary n≥4 unchanged.
- Residual unit_unknown at ACPL/CHCC/FML/GATM is out of Phase 17 promotion scope.
- ADMM remains an excluded shell; PSO remains catalogue-only.
- Phase 17B runs only for detector-specific PROMOTE decisions.
"""
    (OUT / "limitations.md").write_text(limitations, encoding="utf-8")

    promotes = [d for d in decisions if d["decision"] == "PROMOTE"]
    report = f"""# Phase 17A — Gate Review Report (ILP & LUCK)

**Generated (UTC):** `{datetime.now(timezone.utc).isoformat()}`  
**Authoritative analytics:** Stage B corrected observations (independently verified SAFE)  
**Frozen gates authority:** `canonical_capability_readiness.csv` (not overwritten)  
**Rules applied:** existing Phase 12B / 13 / 14 requirements only — **no new rules invented**

---

## Distinction

| Layer | Meaning |
|---|---|
| Data availability | Stage B usable absolute-PKR observations exist |
| Detector eligibility | Existing readiness rules satisfied → may `PROMOTE` |
| Detection results | Only produced in Phase 17B if promoted — **not implied by data** |

---

## Existing eligibility requirements (authoritative)

### Peer-relative
{existing_rules_text['peer_relative']}

### Cross-statement
{existing_rules_text['cross_statement']}

### Historical
{existing_rules_text['historical']}

### Evidence
{existing_rules_text['evidence']}

---

## LUCK safeguards

| Check | Result |
|---|---|
| Quarantine rows = 18 | {len(luck_q)} |
| Revenue note-ref quarantines = 4 | {len(note_rev)} |
| Quarantined rows usable? | {len(luck_usable_q)} |
| `31.1` analytic in Stage B? | {len(note_311_analytic)} |
| `31.1` available in frozen expanded? | {len(frozen_311_available)} |
| Safeguards overall | {"PASS" if luck_safeguards_ok else "FAIL"} |

---

## ILP safeguards

| Check | Result |
|---|---|
| Unit corrections in verification | {len(ilp_corr)} |
| All VERIFIED | {ilp_verified} |

---

## Gate decisions

| Company | Detector | Frozen | Decision | Class |
|---|---|---|---|---|
"""
    for d in decisions:
        report += (
            f"| {d['company_id']} | {d['detector']} | {d['frozen_participate']} | "
            f"**{d['decision']}** | {d['computed_readiness_class']} |\n"
        )

    report += "\n### Explanations\n\n"
    for d in decisions:
        report += (
            f"**{d['company_id']} / {d['detector']} → {d['decision']}**  \n"
            f"{d['explanation']}  \n"
            f"Satisfied: `{d['requirements_satisfied']}`  \n"
            f"Failed: `{d['requirements_failed'] or '—'}`  \n"
            f"Years: `{d['usable_financial_years']}` · Bases: `{d['reporting_bases']}`\n\n"
        )

    report += f"""
## Promotion summary

- Newly promoted company-detector combinations: **{promote_count}**
- Proceed to Phase 17B? **{"YES" if promote_count else "NO — stop after 17A"}**

## Other companies

No additional companies were evaluated for promotion in Phase 17A (scope = ILP, LUCK only).
Frozen participate panels remain 23 / 31 / 25 / 33 unless a future phase updates the canonical file.

## Validation

See `validation_checks.csv`.
"""
    (OUT / "gate_review_report.md").write_text(report, encoding="utf-8")

    summary = {
        "phase": "17A_gate_review",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "promote_count": promote_count,
        "promotions": [
            {"company_id": d["company_id"], "detector": d["detector"]} for d in promotes
        ],
        "proceed_to_17b": promote_count > 0,
        "luck_safeguards_ok": luck_safeguards_ok,
        "validation_pass": sum(1 for c in checks if c["status"] == "pass"),
        "validation_fail": sum(1 for c in checks if c["status"] == "fail"),
    }
    (OUT / "gate_review_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    main()
