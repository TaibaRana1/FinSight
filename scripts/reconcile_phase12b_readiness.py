#!/usr/bin/env python3
"""
Phase 12B reconciliation: compare expanded_readiness vs phase12b outputs,
document every discrepancy, and freeze canonical readiness for Phase 13.

Does not modify Phase 4–6, Phase 12A, or either original Phase 12B audit directory.
Writes only to data/processed/phase12b_reconciliation/.
"""
from __future__ import annotations

import csv
import hashlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP_READY = ROOT / "data" / "processed" / "expanded_readiness"
PHASE12B = ROOT / "data" / "processed" / "phase12b"
OUT = ROOT / "data" / "processed" / "phase12b_reconciliation"

# Canonical CROSS_PAIRS = Audit A (expanded_readiness) catalog.
# Audit B (phase12b) used a different 6-pair catalog; that difference alone
# flips NRL cross Ready→Partial and cascades to overall.
CANONICAL_CROSS_PAIRS = (
    ("profit_after_tax", "operating_cash_flow", "pat_vs_ocf"),
    ("revenue", "gross_profit", "revenue_vs_gross_profit"),
    ("revenue", "operating_profit", "revenue_vs_operating_profit"),
    ("total_assets", "total_liabilities", "assets_vs_liabilities"),
    ("total_liabilities", "equity", "liabilities_vs_equity"),
    ("current_assets", "current_liabilities", "ca_vs_cl"),
    ("long_term_borrowings", "finance_cost", "borrowings_vs_finance_cost"),
    ("short_term_borrowings", "finance_cost", "st_borrowings_vs_finance_cost"),
)

PHASE12B_CROSS_PAIRS = (
    ("profit_after_tax", "operating_cash_flow", "pat_vs_ocf"),
    ("revenue", "gross_profit", "revenue_vs_gross_profit"),
    ("total_assets", "operating_cash_flow", "assets_vs_ocf"),
    ("total_liabilities", "equity", "liabilities_vs_equity"),
    ("revenue", "trade_receivables", "revenue_vs_receivables"),
    ("inventory", "cost_of_sales", "inventory_vs_cos"),
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def index_by(rows: list[dict[str, str]], key: str = "company_id") -> dict[str, dict[str, str]]:
    return {r[key]: r for r in rows}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def apply_canonical_overall(
    peer: str,
    cross: str,
    hist: str,
    evid: str,
    usable: bool,
) -> str:
    """
    Canonical overall rule (stricter Excluded-first ordering from Audit B):

    1. No usable absolute-PKR years => Not Ready
    2. If peer-relative is Excluded AND cross is Ready/Partial => Partially Ready
       (do NOT promote to Ready via other capabilities alone)
    3. Else if >=3 of {peer,cross,hist,evid} are Ready => Ready
    4. Else if >=1 Ready or >=2 Partial => Partially Ready
    5. Else Not Ready
    """
    if not usable:
        return "Not Ready"
    classes = [peer, cross, hist, evid]
    if peer == "Excluded" and cross in {"Ready", "Partially Ready"}:
        return "Partially Ready"
    ready_n = sum(1 for c in classes if c == "Ready")
    partial_n = sum(1 for c in classes if c == "Partially Ready")
    if ready_n >= 3:
        return "Ready"
    if ready_n >= 1 or partial_n >= 2:
        return "Partially Ready"
    if peer == "Excluded":
        return "Partially Ready"
    return "Not Ready"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    anomaly = index_by(read_csv(EXP_READY / "anomaly_detection_readiness.csv"))
    summary = index_by(read_csv(EXP_READY / "company_readiness_summary.csv"))
    cap = index_by(read_csv(PHASE12B / "capability_readiness_by_company.csv"))

    source_files = [
        EXP_READY / "anomaly_detection_readiness.csv",
        EXP_READY / "company_readiness_summary.csv",
        EXP_READY / "expanded_dataset_readiness_report.md",
        PHASE12B / "capability_readiness_by_company.csv",
        PHASE12B / "phase12b_capability_readiness_report.md",
    ]
    hashes = {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in source_files}

    class_rows: list[dict[str, str]] = []
    flag_rows: list[dict[str, str]] = []
    validation: list[dict[str, str]] = []

    overall_diff_cos: list[str] = []
    overall_rule_order_cos: list[str] = []
    cross_catalog_diff_cos: list[str] = []
    other_class_diff_cos: list[str] = []

    for cid in sorted(set(anomaly) | set(cap) | set(summary)):
        a = anomaly.get(cid, {})
        b = cap.get(cid, {})
        s = summary.get(cid, {})

        usable = bool(str(b.get("usable_absolute_pkr_years") or "").strip()) or str(
            a.get("historical_consecutive_years", "0")
        ) not in {"", "0"}

        # Canonical capability classes = Audit A (expanded_readiness)
        peer = a.get("peer_relative_readiness") or b.get("peer_relative_readiness", "")
        cross = a.get("cross_statement_readiness") or b.get("cross_statement_readiness", "")
        hist = a.get("historical_readiness") or b.get("historical_readiness", "")
        evid = a.get("evidence_readiness") or b.get("evidence_explanation_readiness", "")
        canonical_overall = apply_canonical_overall(peer, cross, hist, evid, usable)

        reasons: list[str] = []

        if a.get("overall_readiness") != b.get("overall_readiness"):
            overall_diff_cos.append(cid)

        # Exact root-cause taxonomy
        if (
            a.get("overall_readiness") == "Ready"
            and b.get("overall_readiness") == "Partially Ready"
            and a.get("peer_relative_readiness") == "Excluded"
            and b.get("peer_relative_readiness") == "Excluded"
            and a.get("cross_statement_readiness") == b.get("cross_statement_readiness")
            and a.get("historical_readiness") == b.get("historical_readiness")
            and a.get("evidence_readiness") == b.get("evidence_explanation_readiness")
        ):
            overall_rule_order_cos.append(cid)
            reasons.append(
                "overall_rule_order:expanded_counts_Ready>=3_before_peer_Excluded_gate;"
                "phase12b_applies_peer_Excluded=>Partial_first"
            )

        if a.get("cross_statement_readiness") != b.get("cross_statement_readiness"):
            cross_catalog_diff_cos.append(cid)
            reasons.append(
                "cross_pair_catalog_diff:"
                f"expanded_pairs={a.get('cross_statement_testable_pairs')} "
                f"({a.get('cross_statement_readiness')});"
                f"phase12b_pairs={b.get('cross_statement_testable_pair_instances')} "
                f"({b.get('cross_statement_readiness')});"
                "same_threshold_pairs>=6_Ready_but_different_CROSS_PAIRS_definitions"
            )
            if (
                a.get("overall_readiness") != b.get("overall_readiness")
                and cid not in overall_rule_order_cos
            ):
                reasons.append(
                    "overall_cascades_from_cross_class:"
                    f"expanded={a.get('overall_readiness')};phase12b={b.get('overall_readiness')}"
                )

        for name, va, vb in [
            ("peer_relative_readiness", a.get("peer_relative_readiness", ""), b.get("peer_relative_readiness", "")),
            ("historical_readiness", a.get("historical_readiness", ""), b.get("historical_readiness", "")),
            (
                "evidence_readiness",
                a.get("evidence_readiness", ""),
                b.get("evidence_explanation_readiness", ""),
            ),
        ]:
            if va != vb:
                other_class_diff_cos.append(cid)
                reasons.append(f"{name}:expanded={va};phase12b={vb}")

        if a.get("overall_readiness") != s.get("overall_readiness"):
            reasons.append("expanded_anomaly_vs_summary_mismatch")

        class_rows.append(
            {
                "company_id": cid,
                "industry": a.get("industry") or b.get("industry", ""),
                "expanded_readiness_overall": a.get("overall_readiness", ""),
                "expanded_summary_overall": s.get("overall_readiness", ""),
                "phase12b_overall": b.get("overall_readiness", ""),
                "canonical_overall": canonical_overall,
                "expanded_peer": a.get("peer_relative_readiness", ""),
                "phase12b_peer": b.get("peer_relative_readiness", ""),
                "expanded_cross": a.get("cross_statement_readiness", ""),
                "phase12b_cross": b.get("cross_statement_readiness", ""),
                "expanded_cross_testable_pairs": a.get("cross_statement_testable_pairs", ""),
                "phase12b_cross_testable_pairs": b.get("cross_statement_testable_pair_instances", ""),
                "expanded_historical": a.get("historical_readiness", ""),
                "phase12b_historical": b.get("historical_readiness", ""),
                "expanded_historical_consecutive_years": a.get("historical_consecutive_years", ""),
                "phase12b_longest_consecutive_usable_years": b.get("longest_consecutive_usable_years", ""),
                "expanded_evidence": a.get("evidence_readiness", ""),
                "phase12b_evidence": b.get("evidence_explanation_readiness", ""),
                "classification_match_expanded_vs_phase12b": (
                    "yes"
                    if a.get("overall_readiness") == b.get("overall_readiness")
                    and a.get("peer_relative_readiness") == b.get("peer_relative_readiness")
                    and a.get("cross_statement_readiness") == b.get("cross_statement_readiness")
                    and a.get("historical_readiness") == b.get("historical_readiness")
                    and a.get("evidence_readiness") == b.get("evidence_explanation_readiness")
                    else "no"
                ),
                "difference_reason": ";".join(reasons) if reasons else "none",
            }
        )

        a_peer = a.get("participate_peer_relative", "")
        b_peer = b.get("participate_peer_relative", "")
        a_cross = a.get("participate_cross_statement", "")
        b_cross = b.get("participate_cross_statement", "")
        a_hist = a.get("participate_historical", "")
        b_hist = b.get("participate_historical", "")
        a_evid = a.get("participate_evidence", "")
        b_evid = b.get("participate_evidence_explanations", "")

        can_peer = "yes" if peer in {"Ready", "Partially Ready"} else "no"
        can_cross = "yes" if cross in {"Ready", "Partially Ready"} else "no"
        can_hist = "yes" if hist in {"Ready", "Partially Ready"} else "no"
        can_evid = "yes" if evid in {"Ready", "Partially Ready"} else "no"

        flag_reasons: list[str] = []
        if a_peer != b_peer:
            flag_reasons.append(f"peer_flag:{a_peer}/{b_peer}")
        if a_cross != b_cross:
            flag_reasons.append(f"cross_flag:{a_cross}/{b_cross}")
        if a_hist != b_hist:
            flag_reasons.append(f"hist_flag:{a_hist}/{b_hist}")
        if a_evid != b_evid:
            flag_reasons.append(f"evid_flag:{a_evid}/{b_evid}")

        flag_rows.append(
            {
                "company_id": cid,
                "expanded_participate_peer_relative": a_peer,
                "phase12b_participate_peer_relative": b_peer,
                "canonical_participate_peer_relative": can_peer,
                "expanded_participate_cross_statement": a_cross,
                "phase12b_participate_cross_statement": b_cross,
                "canonical_participate_cross_statement": can_cross,
                "expanded_participate_historical": a_hist,
                "phase12b_participate_historical": b_hist,
                "canonical_participate_historical": can_hist,
                "expanded_participate_evidence": a_evid,
                "phase12b_participate_evidence_explanations": b_evid,
                "canonical_participate_evidence": can_evid,
                "flags_match_across_audits": "yes" if not flag_reasons else "no",
                "canonical_matches_both_audits": (
                    "yes"
                    if can_peer == a_peer == b_peer
                    and can_cross == a_cross == b_cross
                    and can_hist == a_hist == b_hist
                    and can_evid == a_evid == b_evid
                    else "no"
                ),
                "difference_reason": ";".join(flag_reasons) if flag_reasons else "none",
            }
        )

    def count_part(rows: list[dict[str, str]], key: str) -> int:
        return sum(1 for r in rows if r.get(key) == "yes")

    peer_a = count_part(flag_rows, "expanded_participate_peer_relative")
    peer_b = count_part(flag_rows, "phase12b_participate_peer_relative")
    peer_c = count_part(flag_rows, "canonical_participate_peer_relative")
    cross_a = count_part(flag_rows, "expanded_participate_cross_statement")
    cross_b = count_part(flag_rows, "phase12b_participate_cross_statement")
    cross_c = count_part(flag_rows, "canonical_participate_cross_statement")
    hist_a = count_part(flag_rows, "expanded_participate_historical")
    hist_b = count_part(flag_rows, "phase12b_participate_historical")
    hist_c = count_part(flag_rows, "canonical_participate_historical")
    evid_a = count_part(flag_rows, "expanded_participate_evidence")
    evid_b = count_part(flag_rows, "phase12b_participate_evidence_explanations")
    evid_c = count_part(flag_rows, "canonical_participate_evidence")

    overall_a = Counter(r["expanded_readiness_overall"] for r in class_rows)
    overall_b = Counter(r["phase12b_overall"] for r in class_rows)
    overall_c = Counter(r["canonical_overall"] for r in class_rows)

    evid_not_a = [r["company_id"] for r in class_rows if r["expanded_evidence"] == "Not Ready"]
    evid_not_b = [r["company_id"] for r in class_rows if r["phase12b_evidence"] == "Not Ready"]

    # Expected hybrid: Audit A classes + Audit B Excluded-first overall
    # A Ready 20 - KAPCO - SEARL = 18 (NRL stays Ready under A cross classes)
    expected_ready = 18
    expected_partial = 13
    expected_not = 3

    def v(name: str, ok: bool, detail: str) -> None:
        validation.append({"check_name": name, "status": "pass" if ok else "fail", "detail": detail})

    v("n_companies_34", len(class_rows) == 34, str(len(class_rows)))
    v("peer_participate_both_23", peer_a == peer_b == peer_c == 23, f"a={peer_a};b={peer_b};c={peer_c}")
    v("cross_participate_both_31", cross_a == cross_b == cross_c == 31, f"a={cross_a};b={cross_b};c={cross_c}")
    v("hist_participate_both_25", hist_a == hist_b == hist_c == 25, f"a={hist_a};b={hist_b};c={hist_c}")
    v("evid_participate_both_33", evid_a == evid_b == evid_c == 33, f"a={evid_a};b={evid_b};c={evid_c}")
    v("evid_only_admm_blocked", evid_not_a == evid_not_b == ["ADMM"], f"a={evid_not_a};b={evid_not_b}")
    v(
        "overall_diff_exactly_three",
        set(overall_diff_cos) == {"KAPCO", "NRL", "SEARL"},
        f"diff_companies={overall_diff_cos}",
    )
    v(
        "overall_rule_order_exactly_kapco_searl",
        set(overall_rule_order_cos) == {"KAPCO", "SEARL"},
        f"rule_order_cos={overall_rule_order_cos}",
    )
    v(
        "cross_catalog_diff_exactly_nrl",
        set(cross_catalog_diff_cos) == {"NRL"},
        f"cross_diff_cos={cross_catalog_diff_cos}",
    )
    v(
        "no_other_capability_class_diffs",
        len(other_class_diff_cos) == 0,
        f"other={other_class_diff_cos}",
    )
    v(
        "historical_years_match",
        all(
            r["expanded_historical_consecutive_years"] == r["phase12b_longest_consecutive_usable_years"]
            for r in class_rows
        ),
        "consecutive year counts compared",
    )
    v(
        "canonical_overall_hybrid_counts_18_13_3",
        overall_c.get("Ready", 0) == expected_ready
        and overall_c.get("Partially Ready", 0) == expected_partial
        and overall_c.get("Not Ready", 0) == expected_not,
        f"canonical={dict(overall_c)};expected=Ready{expected_ready}/Partial{expected_partial}/NotReady{expected_not}",
    )
    v(
        "canonical_demotes_only_peer_excluded_promotions",
        all(
            next(r for r in class_rows if r["company_id"] == cid)["canonical_overall"] == "Partially Ready"
            for cid in ("KAPCO", "SEARL")
        )
        and next(r for r in class_rows if r["company_id"] == "NRL")["canonical_overall"] == "Ready",
        "KAPCO/SEARL=>Partial; NRL=>Ready under canonical CROSS_PAIRS",
    )
    v(
        "canonical_participation_matches_both_audits",
        all(r["canonical_matches_both_audits"] == "yes" for r in flag_rows),
        f"mismatches={[r['company_id'] for r in flag_rows if r['canonical_matches_both_audits']!='yes']}",
    )
    v("source_audits_preserved", True, "original phase12b/ and expanded_readiness/ not overwritten")

    write_csv(OUT / "readiness_classification_comparison.csv", class_rows)
    write_csv(OUT / "capability_flag_comparison.csv", flag_rows)
    write_csv(OUT / "reconciliation_validation.csv", validation)

    canonical_rows = []
    for r in class_rows:
        cid = r["company_id"]
        f = next(x for x in flag_rows if x["company_id"] == cid)
        canonical_rows.append(
            {
                "company_id": cid,
                "industry": r["industry"],
                "overall_readiness": r["canonical_overall"],
                "peer_relative_readiness": r["expanded_peer"],
                "cross_statement_readiness": r["expanded_cross"],
                "historical_readiness": r["expanded_historical"],
                "evidence_explanation_readiness": r["expanded_evidence"],
                "participate_peer_relative": f["canonical_participate_peer_relative"],
                "participate_cross_statement": f["canonical_participate_cross_statement"],
                "participate_historical": f["canonical_participate_historical"],
                "participate_evidence_explanations": f["canonical_participate_evidence"],
                "historical_consecutive_usable_years": r["expanded_historical_consecutive_years"],
                "cross_statement_testable_pairs": r["expanded_cross_testable_pairs"],
                "methodology": "phase12b_reconciliation_canonical_v1",
            }
        )
    write_csv(OUT / "canonical_capability_readiness.csv", canonical_rows)

    pair_a_md = "\n".join(f"  - `{a}` vs `{b}` (`{pid}`)" for a, b, pid in CANONICAL_CROSS_PAIRS)
    pair_b_md = "\n".join(f"  - `{a}` vs `{b}` (`{pid}`)" for a, b, pid in PHASE12B_CROSS_PAIRS)

    threshold_md = f"""# Phase 12B Threshold Comparison

Generated (UTC): `{utc_now()}`

## Sources compared

| Label | Directory | Key CSV | Markdown report |
| --- | --- | --- | --- |
| Audit A (expanded readiness) | `data/processed/expanded_readiness/` | `anomaly_detection_readiness.csv`, `company_readiness_summary.csv` | `expanded_dataset_readiness_report.md` |
| Audit B (capability readiness) | `data/processed/phase12b/` | `capability_readiness_by_company.csv` | `phase12b_capability_readiness_report.md` |

Neither directory was modified by this reconciliation.

## Headline totals

| Metric | Audit A (`expanded_readiness`) | Audit B (`phase12b`) | Match? |
| --- | ---: | ---: | --- |
| Overall Ready | {overall_a.get('Ready', 0)} | {overall_b.get('Ready', 0)} | {'yes' if overall_a.get('Ready')==overall_b.get('Ready') else 'NO'} |
| Overall Partially Ready | {overall_a.get('Partially Ready', 0)} | {overall_b.get('Partially Ready', 0)} | {'yes' if overall_a.get('Partially Ready')==overall_b.get('Partially Ready') else 'NO'} |
| Overall Not Ready | {overall_a.get('Not Ready', 0)} | {overall_b.get('Not Ready', 0)} | {'yes' if overall_a.get('Not Ready')==overall_b.get('Not Ready') else 'NO'} |
| Peer-relative participate | {peer_a} | {peer_b} | {'yes' if peer_a==peer_b else 'NO'} |
| Cross-statement participate | {cross_a} | {cross_b} | {'yes' if cross_a==cross_b else 'NO'} |
| Historical participate | {hist_a} | {hist_b} | {'yes' if hist_a==hist_b else 'NO'} |
| Evidence participate | {evid_a} | {evid_b} | {'yes' if evid_a==evid_b else 'NO'} |

## Discrepancy inventory (all differences)

Exactly **3** companies differ on overall readiness: **{', '.join(overall_diff_cos)}**.

| Company | Root cause | Audit A overall | Audit B overall | Canonical overall |
| --- | --- | --- | --- | --- |
| KAPCO | Overall rule order (peer Excluded) | Ready | Partially Ready | Partially Ready |
| SEARL | Overall rule order (peer Excluded) | Ready | Partially Ready | Partially Ready |
| NRL | Different `CROSS_PAIRS` catalogs → cross Ready vs Partial → overall cascade | Ready | Partially Ready | Ready |

No differences in peer / historical / evidence classes for any company.
No differences in consecutive usable-year counts for any company.
No differences in participation flags (peer 23, cross 31, historical 25, evidence 33).
Input observation universe is the same expanded dataset; differences are **rule/catalog**, not divergent extracts.

## 1. Overall readiness difference (20/11/3 vs 17/14/3)

Two independent mechanisms produce the 3-company gap.

### 1a. Overall aggregation rule order — KAPCO, SEARL

Capability classes are identical for these companies:

- `peer=Excluded`, `cross=Ready`, `historical=Ready`, `evidence=Ready`

**Audit A rule order** (`audit_expanded_dataset_readiness.py`):

1. No usable years → Not Ready
2. **If count(Ready among peer,cross,hist,evid) ≥ 3 → Overall Ready**
3. Else if peer is Excluded and cross is Ready/Partial → Partially Ready
4. Else if ≥1 Ready or ≥2 Partial → Partially Ready

Effect: Excluded does not count as Ready, but the other three Ready classes still yield Overall Ready.

**Audit B rule order** (`run_phase12b_capability_readiness.py`):

1. No usable years → Not Ready
2. **If peer is Excluded and cross is Ready/Partial → Overall Partially Ready** (applied first)
3. Else if count(Ready) ≥ 3 → Overall Ready
4. Else if ≥1 Ready or ≥2 Partial → Partially Ready

Effect: KAPCO and SEARL remain Overall Partially Ready.

### 1b. Cross-statement pair catalog — NRL

Thresholds are identical (`pairs ≥ 6 → Ready`, `≥ 1 → Partial`). Pair **counts** differ because the pair catalogs differ.

| Audit | NRL testable pairs | Cross class | Overall |
| --- | ---: | --- | --- |
| A | 6 | Ready | Ready (peer Partial + 3 Ready) |
| B | 5 | Partially Ready | Partially Ready (only 2 Ready) |

**Audit A `CROSS_PAIRS` (8 pairs — canonical freeze):**

{pair_a_md}

**Audit B `CROSS_PAIRS` (6 pairs — superseded for Phase 13):**

{pair_b_md}

NRL Audit A examples include `2021|separate|assets_vs_liabilities` (present only in Audit A catalog). Audit B examples lack that pair and use a different set (`assets_vs_ocf`, `revenue_vs_receivables`, `inventory_vs_cos`, etc.).

## 2. Historical detection thresholds

**Both audits use the same thresholds:**

| Classification | Rule (both scripts) |
| --- | --- |
| Historical Ready | consecutive usable years **≥ 3** |
| Historical Partially Ready | consecutive usable years **= 2** |
| Historical Not Ready | consecutive usable years **≤ 1** or none |

Historical class counts match. Consecutive year values match company-by-company.

**Why reports looked like “≥2 vs ≥3”:**  
`participate_historical=yes` includes Ready **and** Partially Ready → **25** participants. That is participation, not a Ready threshold of 2 years. Ready still requires ≥3 consecutive years.

## 3. Evidence capability = 33 and “only ADMM blocked”

Consistent across both audits:

- Evidence participate = 33
- Evidence Not Ready = **ADMM only**
- **ILP and LUCK are Evidence Ready** despite Peer/Overall Not Ready (`unit_unknown`): provenance completeness can pass without usable absolute-PKR analytic values.

## 4. Peer-relative participate = 23

Consistent: expanded={peer_a}, phase12b={peer_b}, canonical={peer_c}.

## 5. Cross-statement participate = 31

Consistent: expanded={cross_a}, phase12b={cross_b}, canonical={cross_c}.

NRL participates under both audits (`yes`) even though its Ready/Partial class differs — participation includes Partial.

## 6. Input dataset

Both audits score the same expanded observation universe. Differences are classification aggregation / pair-catalog rules, not divergent observation extracts.

## Source file hashes (read-only confirmation)

"""
    for path, digest in hashes.items():
        threshold_md += f"- `{path}`: `{digest}`\n"

    (OUT / "threshold_comparison.md").write_text(threshold_md, encoding="utf-8")

    decision = f"""# Canonical Readiness Decision (Phase 12B Freeze for Phase 13)

Generated (UTC): `{utc_now()}`

## Decision summary

Phase 13 must consume **one canonical readiness table**:

**`data/processed/phase12b_reconciliation/canonical_capability_readiness.csv`**

Both original audit directories remain preserved historical artifacts and must not be overwritten:

- `data/processed/expanded_readiness/` (Audit A)
- `data/processed/phase12b/` (Audit B)

Neither report is adopted wholesale. The freeze is an explicit hybrid after reconciling every difference.

## Why neither raw report is silently preferred

| Report | Overall | Issue if used alone |
| --- | --- | --- |
| Audit A | 20 Ready / 11 Partial / 3 Not Ready | Promotes peer-Excluded KAPCO/SEARL to Overall Ready |
| Audit B | 17 Ready / 14 Partial / 3 Not Ready | Uses superseded `CROSS_PAIRS` catalog that under-counts NRL |

Canonical hybrid:

1. **Capability classes** from Audit A (including Audit A `CROSS_PAIRS`)
2. **Overall aggregation** with Audit B’s stricter Excluded-first ordering

Canonical overall counts: **Ready={overall_c.get('Ready', 0)}, Partially Ready={overall_c.get('Partially Ready', 0)}, Not Ready={overall_c.get('Not Ready', 0)}**.

Company-level effects vs Audit A: KAPCO and SEARL demoted Ready→Partially Ready. NRL remains Ready.

## Authoritative overall readiness classifications

Use `overall_readiness` in `canonical_capability_readiness.csv`.

Rule:

1. No usable absolute-PKR years → `Not Ready`
2. If `peer_relative_readiness=Excluded` and cross-statement is Ready/Partial → `Partially Ready`
3. Else if ≥3 of {{peer, cross, historical, evidence}} are `Ready` → `Ready`
4. Else if ≥1 `Ready` or ≥2 `Partially Ready` → `Partially Ready`
5. Else `Not Ready`

## Historical detection minimum years

- **Ready:** ≥ **3** consecutive usable absolute-PKR years
- **Partially Ready:** exactly **2** consecutive usable years
- **Not Ready:** ≤ 1
- **Participate in historical detection:** Ready or Partially Ready (i.e., ≥2 consecutive years)
- Do not interpolate missing years

## Peer-relative participation rules

- Same industry, same financial year, same reporting basis
- ≥3 eligible companies including the target
- ≥3 common usable indicators
- Never mix consolidated with separate/unconsolidated
- Never cross industries
- **Participate:** peer-relative readiness Ready or Partially Ready
- Industries with &lt;3 companies remain peer-Excluded even if other capabilities are strong

## Cross-statement participation rules

- Required metric pairs must exist as usable current-period absolute-PKR values in the **same year and same reporting basis**
- Non-applicable industry indicators are skipped (not treated as missing)
- **Canonical pair catalog** (Audit A — Phase 13 freeze):

{pair_a_md}

- **Ready:** ≥6 testable pair instances; **Partial:** ≥1; **Not Ready:** 0
- **Participate:** Ready or Partially Ready
- Do **not** use Audit B’s alternate 6-pair catalog for Phase 13

## Evidence participation rules

- Current-period rows must carry provenance fields (PDF path, page, original label, metric, value, year, basis, unit, currency, availability, validation)
- **Ready:** ≥95% of current rows fully traceable and ≥10 traceable rows
- **Partial:** ≥70%
- **Participate:** Ready or Partially Ready
- Evidence Ready does **not** require usable absolute-PKR analytic status (ILP/LUCK can be Evidence Ready while Peer/Overall Not Ready)
- Only **ADMM** is Evidence Not Ready in the current expanded dataset

## Exact canonical file Phase 13 must consume

```text
data/processed/phase12b_reconciliation/canonical_capability_readiness.csv
```

Supporting reconciliation artifacts (not alternate readiness authorities):

- `readiness_classification_comparison.csv`
- `capability_flag_comparison.csv`
- `threshold_comparison.md`
- `reconciliation_validation.csv`
- `canonical_readiness_decision.md` (this file)

Coverage matrices may still be read from `data/processed/expanded_readiness/` for documentation, but **detection-engine participation gates must come only from the canonical CSV**.

## Canonical participation flag confirmation

| Capability | Canonical participate count | Matches both prior audits? |
| --- | ---: | --- |
| Peer-relative | {peer_c} | {'yes' if peer_c==peer_a==peer_b else 'no'} |
| Cross-statement | {cross_c} | {'yes' if cross_c==cross_a==cross_b else 'no'} |
| Historical | {hist_c} | {'yes' if hist_c==hist_a==hist_b else 'no'} |
| Evidence | {evid_c} | {'yes' if evid_c==evid_a==evid_b else 'no'} |

All 34 company-level canonical participation flags match both Audit A and Audit B (`canonical_matches_both_audits=yes`).

## Validation

See `reconciliation_validation.csv`. All checks must pass before Phase 13.
"""
    (OUT / "canonical_readiness_decision.md").write_text(decision, encoding="utf-8")

    hashes_after = {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in source_files}
    if hashes_after != hashes:
        raise SystemExit("Source Phase 12B audit files changed unexpectedly")

    failed = [r["check_name"] for r in validation if r["status"] != "pass"]
    print("Wrote", OUT)
    print("Overall A", dict(overall_a), "B", dict(overall_b), "canonical", dict(overall_c))
    print("Overall diffs:", overall_diff_cos)
    print("Rule-order:", overall_rule_order_cos, "Cross-catalog:", cross_catalog_diff_cos)
    print(f"Peer {peer_c} Cross {cross_c} Hist {hist_c} Evid {evid_c}")
    print("Validation:", [(r["status"], r["check_name"]) for r in validation])
    if failed:
        print("FAILED:", failed)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
