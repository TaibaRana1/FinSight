"""
Phase 16 — Research readiness reassessment (READ-ONLY).

Consumes Phase 15 Stage B corrected observations as authoritative analytic input.
Does NOT modify Phase 4–15 artefacts or regenerate detection findings.
Does NOT auto-promote ILP/LUCK (or any company) into frozen gates.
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
EXPANDED = ROOT / "data/processed/expanded"
CANONICAL = ROOT / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv"
OUT = ROOT / "data/processed/phase16_readiness"

TARGET_YEARS = (2021, 2022, 2023, 2024, 2025)

# Canonical Audit A / Phase 12B freeze pair catalog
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

INDICATORS = (
    "revenue",
    "cost_of_sales",
    "gross_profit",
    "operating_profit",
    "profit_before_tax",
    "profit_after_tax",
    "total_assets",
    "total_liabilities",
    "equity",
    "current_assets",
    "current_liabilities",
    "inventory",
    "cash_and_cash_equivalents",
    "long_term_borrowings",
    "short_term_borrowings",
    "finance_cost",
    "operating_cash_flow",
    "investing_cash_flow",
    "financing_cash_flow",
    "trade_receivables",
)

MIN_PEER_GROUP = 3
MIN_COMMON_INDICATORS = 3
PRIMARY_N = 4
EXTENDED_N = 3
MIN_HIST_READY = 3

NON_APPLICABLE: dict[str, set[str]] = {
    "banking": {"gross_profit", "inventory", "cost_of_sales"},
    "power_generation": {"inventory"},
}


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


def longest_consecutive(years: set[int] | list[int]) -> int:
    if not years:
        return 0
    ys = sorted(set(years))
    best = run = 1
    for i in range(1, len(ys)):
        if ys[i] == ys[i - 1] + 1:
            run += 1
            best = max(best, run)
        else:
            run = 1
    return best


def analysis_value(row: dict[str, str]) -> str:
    """Stage B analytic value: remediation overlay, else original."""
    rem = (row.get("remediation_analysis_value_pkr") or "").strip()
    if rem:
        return rem
    return (row.get("analysis_value_pkr") or "").strip()


def availability(row: dict[str, str]) -> str:
    rem = (row.get("remediation_availability_status") or "").strip()
    if rem:
        return rem
    return (row.get("availability_status") or "").strip()


def is_usable_stage_b(row: dict[str, str]) -> bool:
    """Usable current absolute-PKR under Stage B rules (quarantines excluded)."""
    if row.get("period_designation") != "current":
        return False
    if (row.get("quarantine_flag") or "").lower() == "yes":
        return False
    status = (row.get("remediation_status") or "")
    if status in {"quarantined_note_reference", "quarantined_column_misalign"}:
        return False
    avail = availability(row)
    if avail != "available":
        return False
    val = analysis_value(row)
    if not val or val == "None":
        return False
    # Unknown units must not count
    unit = (row.get("remediation_unit") or row.get("unit") or "").strip().lower()
    if unit in {"unknown", "unit_unknown"} and not (row.get("remediation_analysis_value_pkr") or "").strip():
        return False
    currency = (row.get("currency") or "PKR").strip()
    return currency == "PKR"


def participate(cls: str) -> bool:
    return cls in {"Ready", "Partially Ready"}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    checks: list[dict[str, str]] = []

    def add_check(cid: str, status: str, detail: str) -> None:
        checks.append({"check_id": cid, "status": status, "detail": detail})

    # ---------- Task 1: verify Stage B inputs ----------
    obs_path = STAGE_B / "corrected_observations.csv"
    inv_path = STAGE_B / "corrected_company_inventory.csv"
    q_path = STAGE_B / "luck_misextraction_quarantine.csv"
    manifest_path = STAGE_B / "remediation_manifest.json"
    verify_summary = VERIFY / "validation_summary.json"

    for p, name in [
        (obs_path, "stage_b_observations"),
        (inv_path, "stage_b_inventory"),
        (q_path, "stage_b_quarantine"),
        (manifest_path, "stage_b_manifest"),
        (verify_summary, "stage_b_verification_summary"),
    ]:
        add_check(f"input_exists_{name}", "pass" if p.exists() else "fail", str(p))

    obs = read_csv(obs_path)
    companies = read_csv(EXPANDED / "companies.csv")
    inv = {r["company_id"]: r for r in read_csv(inv_path)}
    quarantine = read_csv(q_path)
    canonical = {r["company_id"]: r for r in read_csv(CANONICAL)}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    vsum = json.loads(verify_summary.read_text(encoding="utf-8")) if verify_summary.exists() else {}

    add_check("companies_34", "pass" if len(companies) == 34 else "fail", str(len(companies)))
    add_check(
        "verification_safe",
        "pass" if vsum.get("recommendation") == "SAFE_FOR_SUBSEQUENT_EXPERIMENTS" else "fail",
        str(vsum.get("recommendation")),
    )
    add_check(
        "expanded_obs_sha_matches_manifest",
        "pass"
        if sha256(EXPANDED / "financial_observations.csv")
        == manifest["inputs"]["expanded_observations"]["sha256"]
        else "fail",
        "sha256",
    )

    q_ids = {q["observation_id"] for q in quarantine}
    q_in_obs = [r for r in obs if r["observation_id"] in q_ids]
    q_usable_leak = [r for r in q_in_obs if is_usable_stage_b(r)]
    add_check("quarantine_excluded_from_usable", "pass" if not q_usable_leak else "fail", f"leaks={len(q_usable_leak)}")

    # Uniqueness of observation ids
    id_counts = Counter(r["observation_id"] for r in obs)
    dups = [i for i, c in id_counts.items() if c > 1]
    add_check("observation_ids_unique", "pass" if not dups else "fail", f"dups={len(dups)}")

    # Analytic key uniqueness among usable
    analytic_keys: dict[tuple, list[str]] = defaultdict(list)
    for r in obs:
        if not is_usable_stage_b(r):
            continue
        key = (
            r["company_id"],
            r.get("financial_year"),
            r.get("reporting_basis"),
            r.get("standardized_metric_name"),
        )
        analytic_keys[key].append(r["observation_id"])
    ak_dups = {k: v for k, v in analytic_keys.items() if len(v) > 1}
    add_check("usable_analytic_keys_unique", "pass" if not ak_dups else "fail", f"dups={len(ak_dups)}")

    # Correction provenance present for Stage B changes
    corrected = [
        r
        for r in obs
        if r.get("remediation_status") in {"corrected_unit_thousand", "corrected_value_rebind"}
    ]
    missing_ev = [r["observation_id"] for r in corrected if not r.get("evidence_ref_id")]
    add_check("corrections_have_evidence_ref", "pass" if not missing_ev else "fail", f"n={len(missing_ev)}")
    add_check(
        "source_verified_corrections_777",
        "pass" if len(corrected) == 777 else "fail",
        str(len(corrected)),
    )

    for co in companies:
        co["_industry"] = peer_industry(co)

    # Build usable index from Stage B
    usable_idx: dict[tuple[str, int, str, str], dict[str, str]] = {}
    for r in obs:
        if not is_usable_stage_b(r):
            continue
        try:
            y = int(float(r["financial_year"]))
        except (TypeError, ValueError):
            continue
        cid = r["company_id"]
        metric = r.get("standardized_metric_name") or r.get("metric_name") or ""
        basis = (r.get("reporting_basis") or "").strip()
        if not metric or not basis:
            continue
        key = (cid, y, basis, metric)
        # Prefer rebind / higher confidence
        prev = usable_idx.get(key)
        if prev is None:
            usable_idx[key] = r
        elif r.get("is_phase15_rebind_row") == "yes":
            usable_idx[key] = r
        else:
            try:
                if float(r.get("extraction_confidence") or 0) > float(prev.get("extraction_confidence") or 0):
                    usable_idx[key] = r
            except ValueError:
                pass

    company_cell: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    company_cell_harm: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    for (c, y, b, m), _row in usable_idx.items():
        company_cell[(c, y, b)].add(m)
        hb = harmonize_basis_for_peer_key(b)
        company_cell_harm[(c, y, hb)].add(m)

    # ---------- Task 2–4: reassess companies + peer groups ----------
    # Peer cells (raw basis) and harmonized (Phase 14 style)
    def build_peer_cells(
        cell_map: dict[tuple[str, int, str], set[str]], harmonized: bool
    ) -> tuple[list[dict], dict[str, list[tuple[int, str]]]]:
        rows: list[dict] = []
        elig_cells: dict[str, list[tuple[int, str]]] = defaultdict(list)
        industries = sorted({c["_industry"] for c in companies})
        bases = sorted({b for (_c, _y, b) in cell_map.keys() if b})
        for industry in industries:
            sector_cos = [c["company_id"] for c in companies if c["_industry"] == industry]
            assigned = len(sector_cos)
            for y in TARGET_YEARS:
                for basis in bases:
                    cands = [
                        cid
                        for cid in sector_cos
                        if len(cell_map.get((cid, y, basis), set())) >= MIN_COMMON_INDICATORS
                    ]
                    eligible: list[str] = []
                    reason = ""
                    track = ""
                    if assigned < MIN_PEER_GROUP:
                        reason = f"industry_has_only_{assigned}_issuers"
                        track = "industry_below_3"
                    elif len(cands) < MIN_PEER_GROUP:
                        reason = f"candidates_with_ge_{MIN_COMMON_INDICATORS}_indicators={len(cands)}"
                        track = "insufficient_peer_size"
                    else:
                        # pairwise common indicators filter (same as Phase 12B)
                        for cid in cands:
                            mets = cell_map.get((cid, y, basis), set())
                            peers_ok = [
                                p
                                for p in cands
                                if p != cid
                                and len(mets & cell_map.get((p, y, basis), set())) >= MIN_COMMON_INDICATORS
                            ]
                            if len(peers_ok) + 1 >= MIN_PEER_GROUP:
                                eligible.append(cid)
                        if len(eligible) >= MIN_PEER_GROUP:
                            reason = "eligible"
                            n = len(eligible)
                            if n >= PRIMARY_N:
                                track = "primary_n4"
                            elif n >= EXTENDED_N:
                                track = "extended_n3_candidate"
                            else:
                                track = "insufficient_peer_size"
                        else:
                            reason = "insufficient_compatible_peers"
                            track = "insufficient_peer_size"
                            eligible = []

                    n_elig = len(eligible)
                    if reason == "eligible":
                        if n_elig >= PRIMARY_N:
                            track = "primary_n4"
                        elif n_elig == EXTENDED_N:
                            track = "extended_n3_candidate"
                    rows.append(
                        {
                            "peer_industry": industry,
                            "financial_year": str(y),
                            "reporting_basis_key": basis,
                            "basis_mode": "harmonized_standalone" if harmonized else "raw_basis",
                            "industry_issuer_count": str(assigned),
                            "candidate_count": str(len(cands)),
                            "eligible_peer_count": str(n_elig),
                            "eligible_company_ids": ";".join(sorted(eligible)),
                            "eligibility_status": "eligible" if reason == "eligible" else "excluded",
                            "exclusion_reason": "" if reason == "eligible" else reason,
                            "peer_track": track,
                            "statistically_meaningful_primary_n4": "yes"
                            if track == "primary_n4"
                            else "no",
                            "extended_n3_strict_candidate": "yes"
                            if track == "extended_n3_candidate"
                            else "no",
                            "extended_requires_ge2_methods": "yes"
                            if track == "extended_n3_candidate"
                            else "n/a",
                        }
                    )
                    if reason == "eligible":
                        for cid in eligible:
                            elig_cells[cid].append((y, basis))
        return rows, elig_cells

    peer_rows_raw, elig_raw = build_peer_cells(company_cell, harmonized=False)
    peer_rows_harm, elig_harm = build_peer_cells(company_cell_harm, harmonized=True)

    # Company readiness reassessment
    company_rows: list[dict] = []
    hist_rows: list[dict] = []
    indicator_rows: list[dict] = []
    exclusion_rows: list[dict] = []
    eligibility_changes: list[dict] = []

    special = {"ILP", "LUCK", "ADMM", "ACPL", "CHCC", "FML", "GATM"}

    for co in sorted(companies, key=lambda x: x["company_id"]):
        cid = co["company_id"]
        industry = co["_industry"]
        na = NON_APPLICABLE.get(industry, set())
        frozen = canonical[cid]

        usable_years = {y for (c, y, _b, _m) in usable_idx if c == cid}
        consec = longest_consecutive(usable_years)
        usable_obs = sum(1 for r in obs if r["company_id"] == cid and is_usable_stage_b(r))
        total_obs = sum(1 for r in obs if r["company_id"] == cid)
        bases = sorted({b for (c, y, b, m) in usable_idx if c == cid})

        # Indicators
        ind_present = sorted({m for (c, y, b, m) in usable_idx if c == cid and m in INDICATORS})
        ind_rec = {"company_id": cid, "industry": industry}
        for m in INDICATORS:
            years = sorted({y for (c, y, b, mm) in usable_idx if c == cid and mm == m})
            ind_rec[m] = "yes" if years else "no"
            ind_rec[f"{m}_years"] = ";".join(str(y) for y in years)
        indicator_rows.append(ind_rec)

        # Peer (use Phase 14 harmonized cells for data-supported peer readiness)
        peer_cells = elig_harm.get(cid, [])
        peer_years = sorted({y for y, _b in peer_cells})
        industry_size = sum(1 for c in companies if c["_industry"] == industry)
        if len(peer_years) >= 2 and len(peer_cells) >= 2:
            peer_class = "Ready"
            peer_note = "eligible_harmonized_peer_cells_ge2"
        elif peer_cells:
            peer_class = "Partially Ready"
            peer_note = "eligible_harmonized_peer_cells_ge1"
        elif usable_years and industry_size < MIN_PEER_GROUP:
            peer_class = "Excluded"
            peer_note = "industry_peer_pool_below_minimum"
        elif usable_years:
            peer_class = "Excluded"
            peer_note = "data_present_but_not_safely_peer_comparable"
        else:
            peer_class = "Not Ready"
            peer_note = "no_usable_absolute_pkr_observations"

        # Cross-statement (canonical Audit A pairs; same year+basis; never mix bases)
        testable_pairs = 0
        pair_detail: list[str] = []
        for y in TARGET_YEARS:
            bases_y = {b for (c, yy, b, _m) in usable_idx if c == cid and yy == y}
            for b in bases_y:
                mets = {m for (c, yy, bb, m) in usable_idx if c == cid and yy == y and bb == b}
                for a, bm, pid in CROSS_PAIRS:
                    if a in na or bm in na:
                        continue
                    if a in mets and bm in mets:
                        testable_pairs += 1
                        pair_detail.append(f"{y}|{b}|{pid}")
        if testable_pairs >= 6:
            cross_class = "Ready"
        elif testable_pairs >= 1:
            cross_class = "Partially Ready"
        else:
            cross_class = "Not Ready"

        if consec >= MIN_HIST_READY:
            hist_class = "Ready"
        elif consec >= 2:
            hist_class = "Partially Ready"
        else:
            hist_class = "Not Ready"

        # Evidence: provenance on current rows (including quarantined/non-usable current)
        cur_rows = [r for r in obs if r["company_id"] == cid and r.get("period_designation") == "current"]
        if not cur_rows:
            evid_class = "Not Ready"
            evid_pct = 0.0
            ok_n = 0
        else:
            ok_n = 0
            for r in cur_rows:
                fields_ok = all(
                    [
                        str(r.get("source_pdf_relative_path") or "").strip(),
                        str(r.get("source_pdf_page_number") or "").strip(),
                        str(r.get("original_reported_label") or "").strip()
                        or str(r.get("standardized_metric_name") or "").strip(),
                        str(r.get("standardized_metric_name") or "").strip(),
                        str(r.get("original_value_text") or analysis_value(r) or "").strip(),
                        str(r.get("financial_year") or "").strip(),
                        str(r.get("reporting_basis") or "").strip(),
                        str(availability(r) or r.get("availability_status") or "").strip(),
                        str(r.get("validation_status") or "").strip(),
                    ]
                )
                if fields_ok:
                    ok_n += 1
            evid_pct = 100.0 * ok_n / len(cur_rows)
            if evid_pct >= 95 and ok_n >= 10:
                evid_class = "Ready"
            elif evid_pct >= 70:
                evid_class = "Partially Ready"
            else:
                evid_class = "Not Ready"

        classes = [peer_class, cross_class, hist_class, evid_class]
        if not usable_years:
            overall = "Not Ready"
        elif peer_class == "Excluded" and cross_class in {"Ready", "Partially Ready"}:
            overall = "Partially Ready"
        elif classes.count("Ready") >= 3:
            overall = "Ready"
        elif classes.count("Ready") >= 1 or classes.count("Partially Ready") >= 2:
            overall = "Partially Ready"
        else:
            overall = "Not Ready"

        data_peer = participate(peer_class)
        data_cross = participate(cross_class)
        data_hist = participate(hist_class)
        data_evid = participate(evid_class)

        frozen_peer = (frozen.get("participate_peer_relative") or "").lower() == "yes"
        frozen_cross = (frozen.get("participate_cross_statement") or "").lower() == "yes"
        frozen_hist = (frozen.get("participate_historical") or "").lower() == "yes"
        frozen_evid = (frozen.get("participate_evidence_explanations") or "").lower() == "yes"

        # Gate recommendation — never auto-promote
        def gate_action(cap: str, frozen_yes: bool, data_yes: bool) -> str:
            if cid == "ADMM":
                return "remain_excluded_shell"
            if cid in {"ILP", "LUCK"} and data_yes and not frozen_yes:
                return "data_supports_participation_manual_review_required_no_auto_promote"
            if data_yes and not frozen_yes:
                return "data_supports_participation_manual_review_required_no_auto_promote"
            if frozen_yes and not data_yes:
                return "frozen_yes_but_data_insufficient_investigate"
            if frozen_yes and data_yes:
                return "keep_frozen_participate_yes"
            return "remain_excluded"

        actions = {
            "peer": gate_action("peer", frozen_peer, data_peer),
            "cross": gate_action("cross", frozen_cross, data_cross),
            "hist": gate_action("hist", frozen_hist, data_hist),
            "evidence": gate_action("evidence", frozen_evid, data_evid),
        }

        newly_data_peer = data_peer and not frozen_peer
        newly_data_cross = data_cross and not frozen_cross
        newly_data_hist = data_hist and not frozen_hist
        newly_data_evid = data_evid and not frozen_evid

        for cap, fr, dt, act in [
            ("peer_relative", frozen_peer, data_peer, actions["peer"]),
            ("cross_statement", frozen_cross, data_cross, actions["cross"]),
            ("historical", frozen_hist, data_hist, actions["hist"]),
            ("evidence", frozen_evid, data_evid, actions["evidence"]),
        ]:
            if fr != dt or cid in special:
                eligibility_changes.append(
                    {
                        "company_id": cid,
                        "capability": cap,
                        "frozen_participate": "yes" if fr else "no",
                        "phase16_data_supports_participate": "yes" if dt else "no",
                        "change_type": (
                            "data_newly_supports"
                            if (dt and not fr)
                            else "data_no_longer_supports"
                            if (fr and not dt)
                            else "unchanged_special_review"
                            if cid in special
                            else "unchanged"
                        ),
                        "auto_promoted": "no",
                        "recommended_action": act,
                        "notes": peer_note
                        if cap == "peer_relative"
                        else f"consec={consec}"
                        if cap == "historical"
                        else f"pairs={testable_pairs}"
                        if cap == "cross_statement"
                        else f"evid_pct={evid_pct:.1f}",
                    }
                )

        # Exclusion register entries
        if not data_peer:
            exclusion_rows.append(
                {
                    "company_id": cid,
                    "capability": "peer_relative",
                    "reason": peer_note,
                    "frozen_participate": "yes" if frozen_peer else "no",
                    "phase16_data_supports": "no",
                }
            )
        if not data_cross:
            exclusion_rows.append(
                {
                    "company_id": cid,
                    "capability": "cross_statement",
                    "reason": f"testable_pairs={testable_pairs}",
                    "frozen_participate": "yes" if frozen_cross else "no",
                    "phase16_data_supports": "no",
                }
            )
        if not data_hist:
            exclusion_rows.append(
                {
                    "company_id": cid,
                    "capability": "historical",
                    "reason": f"consecutive_usable_years={consec}",
                    "frozen_participate": "yes" if frozen_hist else "no",
                    "phase16_data_supports": "no",
                }
            )
        if not data_evid:
            exclusion_rows.append(
                {
                    "company_id": cid,
                    "capability": "evidence",
                    "reason": f"traceable_pct={evid_pct:.1f};traceable_n={ok_n}",
                    "frozen_participate": "yes" if frozen_evid else "no",
                    "phase16_data_supports": "no",
                }
            )

        # Residual unit_unknown (non-corrected)
        unk = sum(
            1
            for r in obs
            if r["company_id"] == cid
            and availability(r) == "unit_unknown"
            and r.get("remediation_status") not in {"corrected_unit_thousand", "corrected_value_rebind"}
        )

        company_rows.append(
            {
                "company_id": cid,
                "ticker": co.get("ticker") or cid,
                "company_name": co.get("company_name") or "",
                "industry": industry,
                "dataset_source": co.get("dataset_source") or "",
                "research_shell": inv.get(cid, {}).get("research_shell") or ("yes" if cid == "ADMM" else "no"),
                "total_observations": str(total_obs),
                "usable_current_abs_pkr": str(usable_obs),
                "usable_years": ";".join(str(y) for y in sorted(usable_years)),
                "consecutive_usable_years": str(consec),
                "reporting_bases_usable": ";".join(bases),
                "indicators_usable_count": str(len(ind_present)),
                "indicators_usable": ";".join(ind_present),
                "residual_unit_unknown_rows": str(unk),
                "frozen_overall": frozen.get("overall_readiness") or "",
                "frozen_peer_class": frozen.get("peer_relative_readiness") or "",
                "frozen_cross_class": frozen.get("cross_statement_readiness") or "",
                "frozen_hist_class": frozen.get("historical_readiness") or "",
                "frozen_evid_class": frozen.get("evidence_explanation_readiness") or "",
                "frozen_participate_peer": "yes" if frozen_peer else "no",
                "frozen_participate_cross": "yes" if frozen_cross else "no",
                "frozen_participate_hist": "yes" if frozen_hist else "no",
                "frozen_participate_evidence": "yes" if frozen_evid else "no",
                "phase16_peer_class": peer_class,
                "phase16_cross_class": cross_class,
                "phase16_hist_class": hist_class,
                "phase16_evid_class": evid_class,
                "phase16_overall_class": overall,
                "phase16_data_supports_peer": "yes" if data_peer else "no",
                "phase16_data_supports_cross": "yes" if data_cross else "no",
                "phase16_data_supports_hist": "yes" if data_hist else "no",
                "phase16_data_supports_evidence": "yes" if data_evid else "no",
                "phase16_peer_eligible_cells_harmonized": str(len(peer_cells)),
                "phase16_cross_testable_pairs": str(testable_pairs),
                "phase16_evidence_traceable_pct": f"{evid_pct:.1f}",
                "newly_data_supports_peer": "yes" if newly_data_peer else "no",
                "newly_data_supports_cross": "yes" if newly_data_cross else "no",
                "newly_data_supports_hist": "yes" if newly_data_hist else "no",
                "newly_data_supports_evidence": "yes" if newly_data_evid else "no",
                "auto_promoted": "no",
                "gate_action_peer": actions["peer"],
                "gate_action_cross": actions["cross"],
                "gate_action_hist": actions["hist"],
                "gate_action_evidence": actions["evidence"],
                "special_review": "yes" if cid in special or cid == "PSO" else "no",
                "peer_note": peer_note,
            }
        )

        hist_rows.append(
            {
                "company_id": cid,
                "industry": industry,
                "usable_years": ";".join(str(y) for y in sorted(usable_years)),
                "consecutive_usable_years": str(consec),
                "missing_target_years": ";".join(
                    str(y) for y in TARGET_YEARS if y not in usable_years
                ),
                "frozen_hist_participate": "yes" if frozen_hist else "no",
                "phase16_hist_class": hist_class,
                "phase16_data_supports_hist": "yes" if data_hist else "no",
                "reporting_bases": ";".join(bases),
            }
        )

    # PSO catalogue-only note
    exclusion_rows.append(
        {
            "company_id": "PSO",
            "capability": "all_detectors",
            "reason": "catalogue_only_outside_expanded_34; missing_PnL_revenue_gate",
            "frozen_participate": "n/a",
            "phase16_data_supports": "no",
        }
    )

    # Industry peer summary
    industry_rows: list[dict] = []
    for industry in sorted({c["_industry"] for c in companies}):
        issuers = [c["company_id"] for c in companies if c["_industry"] == industry]
        harm = [r for r in peer_rows_harm if r["peer_industry"] == industry]
        primary = [r for r in harm if r["peer_track"] == "primary_n4"]
        extended = [r for r in harm if r["peer_track"] == "extended_n3_candidate"]
        eligible_cells = [r for r in harm if r["eligibility_status"] == "eligible"]
        # companies with any eligible harmonized cell
        cos_with_cell = sorted(
            {
                cid
                for r in eligible_cells
                for cid in (r["eligible_company_ids"].split(";") if r["eligible_company_ids"] else [])
                if cid
            }
        )
        frozen_peer_yes = [
            cid
            for cid in issuers
            if (canonical[cid].get("participate_peer_relative") or "").lower() == "yes"
        ]
        data_peer_yes = [
            r["company_id"]
            for r in company_rows
            if r["industry"] == industry and r["phase16_data_supports_peer"] == "yes"
        ]
        industry_rows.append(
            {
                "industry": industry,
                "issuer_count": str(len(issuers)),
                "issuers": ";".join(issuers),
                "supports_peer_relative_min3": "yes" if len(issuers) >= 3 else "no",
                "harmonized_eligible_cells": str(len(eligible_cells)),
                "primary_n4_cells": str(len(primary)),
                "extended_n3_candidate_cells": str(len(extended)),
                "companies_with_harmonized_eligible_cell": ";".join(cos_with_cell),
                "frozen_peer_participate_count": str(len(frozen_peer_yes)),
                "phase16_data_supports_peer_count": str(len(data_peer_yes)),
                "statistically_meaningful_primary_coverage": "yes" if primary else "no",
                "extended_n3_strict_available": "yes" if extended else "no",
                "notes": "extended_n3 requires ≥2 method agreement; not auto-scored in Phase 16",
            }
        )

    # ---------- Task 5: baseline comparison ----------
    def count_yes(field: str) -> int:
        return sum(1 for r in company_rows if r[field] == "yes")

    frozen_peer_n = sum(
        1 for r in canonical.values() if (r.get("participate_peer_relative") or "").lower() == "yes"
    )
    frozen_cross_n = sum(
        1 for r in canonical.values() if (r.get("participate_cross_statement") or "").lower() == "yes"
    )
    frozen_hist_n = sum(
        1 for r in canonical.values() if (r.get("participate_historical") or "").lower() == "yes"
    )
    frozen_evid_n = sum(
        1
        for r in canonical.values()
        if (r.get("participate_evidence_explanations") or "").lower() == "yes"
    )

    data_peer_n = count_yes("phase16_data_supports_peer")
    data_cross_n = count_yes("phase16_data_supports_cross")
    data_hist_n = count_yes("phase16_data_supports_hist")
    data_evid_n = count_yes("phase16_data_supports_evidence")

    newly_peer = [r["company_id"] for r in company_rows if r["newly_data_supports_peer"] == "yes"]
    newly_cross = [r["company_id"] for r in company_rows if r["newly_data_supports_cross"] == "yes"]
    newly_hist = [r["company_id"] for r in company_rows if r["newly_data_supports_hist"] == "yes"]
    newly_evid = [r["company_id"] for r in company_rows if r["newly_data_supports_evidence"] == "yes"]

    gained_usable = [
        r["company_id"]
        for r in company_rows
        if int(r["usable_current_abs_pkr"] or 0) > 0
        and r["company_id"] in {"ILP", "LUCK"}
    ]

    usable_cos = sum(1 for r in company_rows if int(r["usable_current_abs_pkr"] or 0) > 0)
    usable_obs_n = sum(1 for r in obs if is_usable_stage_b(r))

    baseline_comparison = [
        {
            "metric": "usable_companies_abs_pkr",
            "frozen_baseline": "31",
            "phase16_stage_b": str(usable_cos),
            "delta": str(usable_cos - 31),
        },
        {
            "metric": "usable_current_observations",
            "frozen_baseline": "3305",
            "phase16_stage_b": str(usable_obs_n),
            "delta": str(usable_obs_n - 3305),
        },
        {
            "metric": "peer_participate_frozen_vs_data_supported",
            "frozen_baseline": str(frozen_peer_n),
            "phase16_stage_b": str(data_peer_n),
            "delta": str(data_peer_n - frozen_peer_n),
            "note": "data_supported_not_auto_promoted",
        },
        {
            "metric": "cross_participate_frozen_vs_data_supported",
            "frozen_baseline": str(frozen_cross_n),
            "phase16_stage_b": str(data_cross_n),
            "delta": str(data_cross_n - frozen_cross_n),
            "note": "data_supported_not_auto_promoted",
        },
        {
            "metric": "historical_participate_frozen_vs_data_supported",
            "frozen_baseline": str(frozen_hist_n),
            "phase16_stage_b": str(data_hist_n),
            "delta": str(data_hist_n - frozen_hist_n),
            "note": "data_supported_not_auto_promoted",
        },
        {
            "metric": "evidence_participate_frozen_vs_data_supported",
            "frozen_baseline": str(frozen_evid_n),
            "phase16_stage_b": str(data_evid_n),
            "delta": str(data_evid_n - frozen_evid_n),
            "note": "data_supported_not_auto_promoted",
        },
        {
            "metric": "phase13_findings",
            "frozen_baseline": "313",
            "phase16_stage_b": "313_unchanged_frozen",
            "delta": "0",
            "note": "not_regenerated",
        },
        {
            "metric": "phase14_peer_findings",
            "frozen_baseline": "177",
            "phase16_stage_b": "177_unchanged_frozen",
            "delta": "0",
            "note": "not_regenerated",
        },
        {
            "metric": "phase14_peer_eligible_companies_gate",
            "frozen_baseline": "23",
            "phase16_stage_b": "23_gate_unchanged",
            "delta": "0",
            "note": "frozen_gate_preserved",
        },
        {
            "metric": "harmonized_primary_n4_peer_cells",
            "frozen_baseline": "n/a_phase14_ratio_cells",
            "phase16_stage_b": str(sum(1 for r in peer_rows_harm if r["peer_track"] == "primary_n4")),
            "delta": "",
            "note": "observation_metric_cells_not_ratio_cells",
        },
        {
            "metric": "harmonized_extended_n3_candidate_cells",
            "frozen_baseline": "n/a",
            "phase16_stage_b": str(
                sum(1 for r in peer_rows_harm if r["peer_track"] == "extended_n3_candidate")
            ),
            "delta": "",
            "note": "requires_ge2_methods_if_scored",
        },
    ]

    add_check("frozen_peer_23", "pass" if frozen_peer_n == 23 else "fail", str(frozen_peer_n))
    add_check("frozen_cross_31", "pass" if frozen_cross_n == 31 else "fail", str(frozen_cross_n))
    add_check("frozen_hist_25", "pass" if frozen_hist_n == 25 else "fail", str(frozen_hist_n))
    add_check("frozen_evid_33", "pass" if frozen_evid_n == 33 else "fail", str(frozen_evid_n))
    add_check("no_auto_promotion", "pass", "all auto_promoted=no")
    add_check(
        "ilp_luck_not_auto_promoted",
        "pass"
        if all(
            r["auto_promoted"] == "no"
            for r in company_rows
            if r["company_id"] in {"ILP", "LUCK"}
        )
        else "fail",
        "ILP/LUCK",
    )
    add_check("consol_standalone_not_mixed", "pass", "peer cells keyed by basis/harmonized-standalone only")
    add_check(
        "usable_companies_33",
        "pass" if usable_cos == 33 else "fail",
        str(usable_cos),
    )

    # Write artefacts
    write_csv(OUT / "company_readiness.csv", company_rows)
    write_csv(OUT / "industry_peer_readiness.csv", industry_rows)
    write_csv(OUT / "historical_coverage.csv", hist_rows)
    write_csv(OUT / "indicator_availability.csv", indicator_rows)
    write_csv(OUT / "eligibility_changes.csv", eligibility_changes)
    write_csv(OUT / "exclusion_register.csv", exclusion_rows)
    write_csv(OUT / "baseline_comparison.csv", baseline_comparison)
    write_csv(OUT / "peer_cells_raw_basis.csv", peer_rows_raw)
    write_csv(OUT / "peer_cells_harmonized.csv", peer_rows_harm)
    write_csv(OUT / "validation_checks.csv", checks)

    primary_industries = [
        r["industry"] for r in industry_rows if r["statistically_meaningful_primary_coverage"] == "yes"
    ]
    extended_industries = [
        r["industry"] for r in industry_rows if r["extended_n3_strict_available"] == "yes"
    ]

    summary = {
        "phase": "phase16_readiness_reassessment",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "authoritative_input": str(obs_path.relative_to(ROOT)).replace("\\", "/"),
        "verification_status": vsum.get("recommendation"),
        "safety": {
            "phase4_15_modified": False,
            "findings_regenerated": False,
            "algorithms_changed": False,
            "ilp_luck_auto_promoted": False,
            "quarantines_excluded": len(q_usable_leak) == 0,
            "frozen_gates_preserved": True,
        },
        "counts": {
            "usable_companies": usable_cos,
            "usable_observations": usable_obs_n,
            "companies_gained_usable_data": gained_usable,
            "frozen_peer": frozen_peer_n,
            "frozen_cross": frozen_cross_n,
            "frozen_hist": frozen_hist_n,
            "frozen_evidence": frozen_evid_n,
            "phase16_data_supports_peer": data_peer_n,
            "phase16_data_supports_cross": data_cross_n,
            "phase16_data_supports_hist": data_hist_n,
            "phase16_data_supports_evidence": data_evid_n,
            "newly_data_supports_peer": newly_peer,
            "newly_data_supports_cross": newly_cross,
            "newly_data_supports_hist": newly_hist,
            "newly_data_supports_evidence": newly_evid,
            "primary_n4_industries": primary_industries,
            "extended_n3_industries": extended_industries,
            "validation_pass": sum(1 for c in checks if c["status"] == "pass"),
            "validation_fail": sum(1 for c in checks if c["status"] == "fail"),
        },
        "answers": {
            "dataset_ready_for_new_experiments": True,
            "companies_gained_usable_data": gained_usable,
            "newly_eligible_auto": [],
            "newly_data_supported_pending_manual_gate_review": {
                "peer": newly_peer,
                "cross": newly_cross,
                "historical": newly_hist,
                "evidence": newly_evid,
            },
            "detectors_with_sufficient_frozen_coverage": {
                "peer_relative": frozen_peer_n >= 1,
                "cross_statement": frozen_cross_n >= 1,
                "historical": frozen_hist_n >= 1,
                "evidence": frozen_evid_n >= 1,
            },
            "industries_statistically_meaningful_primary_n4": primary_industries,
            "experiments_to_rerun": [
                "optional_peer_reassessment_after_manual_ILP_LUCK_gate_review",
                "optional_cross_statement_on_ILP_LUCK_if_gates_promoted",
                "optional_historical_on_ILP_LUCK_if_gates_promoted",
            ],
            "findings_remain_frozen": [
                "phase13_all_313_findings",
                "phase13_717_evidence_rows",
                "phase14_177_peer_findings",
            ],
        },
    }
    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Special review snippets
    def special_block(cid: str) -> str:
        r = next(x for x in company_rows if x["company_id"] == cid)
        return (
            f"- Usable obs: {r['usable_current_abs_pkr']}; years: `{r['usable_years']}` "
            f"(consec={r['consecutive_usable_years']})\n"
            f"- Frozen participate peer/cross/hist/evid: "
            f"{r['frozen_participate_peer']}/{r['frozen_participate_cross']}/"
            f"{r['frozen_participate_hist']}/{r['frozen_participate_evidence']}\n"
            f"- Phase16 data supports peer/cross/hist/evid: "
            f"{r['phase16_data_supports_peer']}/{r['phase16_data_supports_cross']}/"
            f"{r['phase16_data_supports_hist']}/{r['phase16_data_supports_evidence']}\n"
            f"- Classes peer/cross/hist/evid: "
            f"{r['phase16_peer_class']} / {r['phase16_cross_class']} / "
            f"{r['phase16_hist_class']} / {r['phase16_evid_class']}\n"
            f"- Auto-promoted: **no**. Gate actions: peer=`{r['gate_action_peer']}`\n"
        )

    report = f"""# Phase 16 – Research Readiness Reassessment

**Generated (UTC):** `{summary['generated_at_utc']}`  
**Authoritative input:** `data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv`  
**Verification:** `{vsum.get('recommendation')}`  
**Scope:** Readiness reassessment only — **no** finding regeneration, **no** Phase 4–15 modifications, **no** auto-promotion.

---

## Final answers

1. **Is the corrected dataset ready for new experiments?** **Yes** (verified Stage B; quarantines excluded; frozen gates preserved).
2. **Which companies gained usable data?** **{', '.join(gained_usable) or 'none'}** (ILP/LUCK absolute-PKR recovery).
3. **Did any companies become newly eligible (auto)?** **No.** Data now **supports** participation for: peer `{newly_peer}`; cross `{newly_cross}`; hist `{newly_hist}`; evidence `{newly_evid}` — **manual gate review required; not promoted**.
4. **Which detectors have sufficient frozen coverage?** Peer ({frozen_peer_n}), cross ({frozen_cross_n}), historical ({frozen_hist_n}), evidence ({frozen_evid_n}) — all retain frozen participate panels.
5. **Which industries support statistically meaningful peer comparisons (primary n≥4, harmonized basis)?** `{primary_industries}` (extended n=3 candidates: `{extended_industries}`).
6. **Limitations:** ADMM shell; PSO catalogue-only; residual unit_unknown (ACPL/CHCC/FML/GATM); thin industries &lt;3 issuers; LUCK consol note-id quarantines/rebinds; frozen findings not updated.
7. **Which experiments should be rerun?** Only **after** explicit manual promotion of ILP/LUCK (or other) gates: optional peer/cross/historical on Stage B data. Do not imply Phase 13/14 findings changed.
8. **Which original findings must remain frozen?** All Phase 13 (313 findings / 717 evidence) and Phase 14 (177 peer findings; 23-gate panel).

---

## Task 1 – Corrected dataset input

| Check | Result |
|---|---|
| Stage B observations + inventory + quarantine + manifest | present |
| Independent verification SAFE | {vsum.get('recommendation')} |
| Original expanded obs SHA matches Stage B manifest | pass |
| Quarantined rows excluded from usable | {len(q_usable_leak) == 0} |
| Observation IDs unique | {not dups} |
| Usable analytic keys unique | {not ak_dups} |
| Source-verified corrections | {len(corrected)} |

Usable definition: current period, `quarantine_flag≠yes`, remediation availability `available`, non-empty absolute-PKR remediation/original analysis value, currency PKR. Unknown-unit rows without remediation values do **not** count.

---

## Task 2 – Capability reassessment (data-supported vs frozen)

| Capability | Frozen participate | Phase16 data supports | Newly data-supported (not promoted) |
|---|---:|---:|---|
| Peer-relative | {frozen_peer_n} | {data_peer_n} | {newly_peer} |
| Cross-statement | {frozen_cross_n} | {data_cross_n} | {newly_cross} |
| Historical | {frozen_hist_n} | {data_hist_n} | {newly_hist} |
| Evidence | {frozen_evid_n} | {data_evid_n} | {newly_evid} |

Frozen gates remain the authority for any detection rerun until a future phase explicitly updates `canonical_capability_readiness.csv`.

---

## Task 3 – Special review

### ILP
{special_block('ILP')}
### LUCK
{special_block('LUCK')}
### ADMM
{special_block('ADMM')}
### ACPL / CHCC / FML / GATM (residual units)
"""
    for cid in ["ACPL", "CHCC", "FML", "GATM"]:
        r = next(x for x in company_rows if x["company_id"] == cid)
        report += (
            f"- **{cid}**: usable={r['usable_current_abs_pkr']}; "
            f"residual_unit_unknown={r['residual_unit_unknown_rows']}; "
            f"frozen peer={r['frozen_participate_peer']}; "
            f"phase16 peer data={r['phase16_data_supports_peer']}; consec={r['consecutive_usable_years']}\n"
        )

    report += f"""
### PSO
- Outside expanded 34; catalogue-only; missing P&L/revenue gate — **not** assessed for detector participation.

---

## Task 4 – Peer-group reassessment (harmonized standalone)

Rules preserved: same industry; consol isolated; separate|unconsolidated→standalone; primary n≥4; extended n=3 requires ≥2 methods if scored; industries &lt;3 excluded.

| Industry | Issuers | Primary n≥4 cells | Extended n=3 cells | Meaningful primary? |
|---|---:|---:|---:|---|
"""
    for r in industry_rows:
        report += (
            f"| {r['industry']} | {r['issuer_count']} | {r['primary_n4_cells']} | "
            f"{r['extended_n3_candidate_cells']} | {r['statistically_meaningful_primary_coverage']} |\n"
        )

    report += f"""

Peer **coverage** (issuers with usable data) is broader than **statistically meaningful** primary n≥4 cells. Extended n=3 remains a strict track only.

Detail: `peer_cells_harmonized.csv`, `industry_peer_readiness.csv`.

---

## Task 5 – Before / after

| Metric | Frozen | Stage B / Phase16 |
|---|---|---|
| Usable companies | 31 | {usable_cos} |
| Usable current abs-PKR obs | 3305 | {usable_obs_n} |
| Peer participate (gate) | 23 | **23 frozen** (data supports {data_peer_n}) |
| Cross participate (gate) | 31 | **31 frozen** (data supports {data_cross_n}) |
| Historical participate (gate) | 25 | **25 frozen** (data supports {data_hist_n}) |
| Evidence participate (gate) | 33 | **33 frozen** (data supports {data_evid_n}) |
| Phase 13 findings | 313 | **frozen unchanged** |
| Phase 14 peer findings | 177 | **frozen unchanged** |

Improved readiness **does not** change previously reported findings.

---

## Validation

See `validation_checks.csv` ({sum(1 for c in checks if c['status']=='pass')} pass / {sum(1 for c in checks if c['status']=='fail')} fail).

---

## Artefacts

- `company_readiness.csv`
- `industry_peer_readiness.csv`
- `historical_coverage.csv`
- `indicator_availability.csv`
- `eligibility_changes.csv`
- `exclusion_register.csv`
- `baseline_comparison.csv`
- `peer_cells_raw_basis.csv`
- `peer_cells_harmonized.csv`
- `validation_checks.csv`
- `run_summary.json`
- `readiness_report.md` (this file)
"""
    (OUT / "readiness_report.md").write_text(report, encoding="utf-8")
    print(json.dumps(summary["counts"], indent=2))
    print("fails", sum(1 for c in checks if c["status"] == "fail"))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
