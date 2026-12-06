"""
Phase 15 Stage B – controlled dataset remediation.

Writes ONLY under data/processed/phase15_dataset_remediation/stage_b/.
Does not modify Phase 4–14 artefacts, raw PDFs, or original observation CSVs.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phase15.unit_evidence import (  # noqa: E402
    extract_luck_consol_line_pair,
    is_note_reference_value,
    verify_unit_and_value,
)

# LUCK consolidated P&L lines known to print note-id then current/comparative amounts
LUCK_CONSOL_REBIND_LABELS: dict[str, tuple[str, ...]] = {
    "revenue": ("Revenue",),
    "cost_of_sales": ("Cost of sales",),
}
from psx_extraction.value_parsing import detect_unit  # noqa: E402

OUT = ROOT / "data/processed/phase15_dataset_remediation/stage_b"
EXPANDED_OBS = ROOT / "data/processed/expanded/financial_observations.csv"
EXPANDED_COS = ROOT / "data/processed/expanded/companies.csv"
READY = ROOT / "data/processed/phase12b_reconciliation/canonical_capability_readiness.csv"
AUDIT_INV = ROOT / "data/processed/company_dataset_audit/company_inventory.csv"

TARGET_UNIT_FIX = {"ILP", "LUCK"}
VERSION = "phase15_remediation_v1"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows and fieldnames is None:
        path.write_text("", encoding="utf-8")
        return
    fields = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_float(v: object) -> float | None:
    if v is None:
        return None
    s = str(v).strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def is_usable(row: dict[str, str]) -> bool:
    return (
        row.get("period_designation") == "current"
        and row.get("availability_status") == "available"
        and (row.get("analysis_value_pkr") or "").strip() not in {"", "None"}
    )


def rem_usable(row: dict[str, str]) -> bool:
    """Usability on remediates view."""
    if row.get("period_designation") != "current":
        return False
    if row.get("remediation_status") in {
        "quarantined_note_reference",
        "quarantined_column_misalign",
    }:
        return False
    avail = row.get("remediation_availability_status") or row.get("availability_status")
    val = row.get("remediation_analysis_value_pkr")
    if val is None or str(val).strip() == "":
        val = row.get("analysis_value_pkr")
    return avail == "available" and str(val).strip() not in {"", "None"}


def consecutive_years(years: list[int]) -> int:
    if not years:
        return 0
    years = sorted(set(years))
    best = run = 1
    for i in range(1, len(years)):
        if years[i] == years[i - 1] + 1:
            run += 1
            best = max(best, run)
        else:
            run = 1
    return best


def base_remediation_fields(row: dict[str, str]) -> dict[str, str]:
    return {
        **row,
        "remediation_status": "passthrough_frozen",
        "remediation_reason": "outside_stage_b_unit_scope_or_already_usable",
        "remediation_unit": row.get("unit") or "",
        "remediation_unit_scale": row.get("unit_scale_factor") or "",
        "remediation_analysis_value_pkr": row.get("analysis_value_pkr") or "",
        "remediation_availability_status": row.get("availability_status") or "",
        "remediation_normalized_from_original": "",
        "evidence_ref_id": "",
        "quarantine_flag": "no",
        "source_observation_id": row.get("observation_id") or "",
        "is_phase15_rebind_row": "no",
    }


def process_ilp_luck_row(
    row: dict[str, str],
    evidence_rows: list[dict[str, str]],
    unit_recon: list[dict[str, str]],
    quarantine_rows: list[dict[str, str]],
) -> dict[str, str]:
    out = base_remediation_fields(row)
    oid = row["observation_id"]
    pdf = (row.get("source_pdf_relative_path") or "").replace("\\", "/")
    page = int(float(row["source_pdf_page_number"]))
    raw_text = row.get("original_value_text") or ""
    raw_num = parse_float(row.get("original_value_numeric"))
    metric = row.get("standardized_metric_name") or ""
    basis = row.get("reporting_basis") or ""
    period = row.get("period_designation") or ""

    # --- LUCK consolidated revenue note-reference quarantine ---
    if (
        row["company_id"] == "LUCK"
        and metric == "revenue"
        and basis == "consolidated"
        and period == "current"
        and is_note_reference_value(raw_text, raw_num)
    ):
        out.update(
            {
                "remediation_status": "quarantined_note_reference",
                "remediation_reason": "LUCK consolidated revenue captured note id (e.g. 31.1); never scaled",
                "remediation_unit": "unknown",
                "remediation_unit_scale": "",
                "remediation_analysis_value_pkr": "",
                "remediation_availability_status": "quarantined",
                "quarantine_flag": "yes",
                "evidence_ref_id": f"Q_{oid}",
            }
        )
        quarantine_rows.append(
            {
                "quarantine_id": f"Q_{oid}",
                "observation_id": oid,
                "company_id": "LUCK",
                "financial_year": row.get("financial_year"),
                "reporting_basis": basis,
                "period_designation": period,
                "metric": metric,
                "original_value_text": raw_text,
                "original_value_numeric": row.get("original_value_numeric"),
                "source_pdf_relative_path": pdf,
                "source_pdf_page_number": str(page),
                "quarantine_reason": "note_reference_not_revenue",
                "scaled": "no",
            }
        )
        unit_recon.append(
            {
                "reconciliation_id": f"UR_{oid}",
                "company": "LUCK",
                "financial_year": row.get("financial_year"),
                "statement_type": row.get("statement_type"),
                "reporting_basis": basis,
                "metric": metric,
                "period_designation": period,
                "original_extracted_value": raw_text,
                "original_unit": row.get("unit"),
                "verified_source_unit": "thousand_header_present",
                "normalized_pkr_value": "",
                "pdf_page_reference": str(page),
                "pdf_path": pdf,
                "verification_status": "quarantined_note_reference",
                "correction_reason": "note id must not be normalized",
                "observation_id": oid,
            }
        )
        return out

    # --- LUCK consolidated comparative column misalignment ---
    # When current was a note id, extractor often stored true current in comparative.
    if (
        row["company_id"] == "LUCK"
        and metric in LUCK_CONSOL_REBIND_LABELS
        and basis == "consolidated"
        and period == "comparative"
    ):
        pair = extract_luck_consol_line_pair(pdf, page, LUCK_CONSOL_REBIND_LABELS[metric])
        if pair and normalize_match(pair["current_raw"], raw_text):
            out.update(
                {
                    "remediation_status": "quarantined_column_misalign",
                    "remediation_reason": "comparative column holds current-year amount due to note-column shift",
                    "remediation_analysis_value_pkr": "",
                    "remediation_availability_status": "quarantined",
                    "quarantine_flag": "yes",
                    "evidence_ref_id": f"Q_{oid}",
                }
            )
            quarantine_rows.append(
                {
                    "quarantine_id": f"Q_{oid}",
                    "observation_id": oid,
                    "company_id": "LUCK",
                    "financial_year": row.get("financial_year"),
                    "reporting_basis": basis,
                    "period_designation": period,
                    "metric": metric,
                    "original_value_text": raw_text,
                    "original_value_numeric": row.get("original_value_numeric"),
                    "source_pdf_relative_path": pdf,
                    "source_pdf_page_number": str(page),
                    "quarantine_reason": "column_misalign_current_stored_as_comparative",
                    "scaled": "no",
                }
            )
            return out

    # Already usable absolute-PKR — preserve
    if row.get("availability_status") == "available" and (row.get("analysis_value_pkr") or "").strip():
        out.update(
            {
                "remediation_status": "preserved_already_normalized",
                "remediation_reason": "existing absolute-PKR analysis value retained",
            }
        )
        return out

    # Non unit_unknown — preserve status
    if row.get("availability_status") != "unit_unknown" and (row.get("unit") or "").lower() != "unknown":
        out.update(
            {
                "remediation_status": "preserved_non_unknown_unit",
                "remediation_reason": f"availability={row.get('availability_status')}",
            }
        )
        return out

    # --- Unit-unknown path: PDF verify then normalize ---
    evidence = verify_unit_and_value(pdf, page, raw_text)
    evid_id = f"EV_{oid}"
    header = str(evidence.get("header_quote") or "")
    unit = str(evidence.get("unit") or "unknown")
    scale = evidence.get("scale")
    value_ok = bool(evidence.get("value_on_source_page") or evidence.get("value_in_page_window"))

    evidence_rows.append(
        {
            "evidence_ref_id": evid_id,
            "observation_id": oid,
            "company_id": row["company_id"],
            "financial_year": row.get("financial_year"),
            "pdf_path": pdf,
            "source_page": str(page),
            "evidence_page": str(evidence.get("evidence_page") or ""),
            "header_quote": header,
            "detected_unit": unit,
            "detected_scale": "" if scale is None else str(scale),
            "value_on_source_page": "yes" if evidence.get("value_on_source_page") else "no",
            "value_in_page_window": "yes" if evidence.get("value_in_page_window") else "no",
            "pdf_exists": "yes" if evidence.get("pdf_exists") else "no",
        }
    )

    if is_note_reference_value(raw_text, raw_num):
        out.update(
            {
                "remediation_status": "quarantined_note_reference",
                "remediation_reason": "value matches note-reference pattern; not scaled",
                "remediation_availability_status": "quarantined",
                "quarantine_flag": "yes",
                "evidence_ref_id": evid_id,
                "remediation_analysis_value_pkr": "",
            }
        )
        quarantine_rows.append(
            {
                "quarantine_id": f"Q_{oid}",
                "observation_id": oid,
                "company_id": row["company_id"],
                "financial_year": row.get("financial_year"),
                "reporting_basis": basis,
                "period_designation": period,
                "metric": metric,
                "original_value_text": raw_text,
                "original_value_numeric": row.get("original_value_numeric"),
                "source_pdf_relative_path": pdf,
                "source_pdf_page_number": str(page),
                "quarantine_reason": "note_reference_pattern",
                "scaled": "no",
            }
        )
        return out

    if unit == "thousand" and scale == 1000 and value_ok and raw_num is not None:
        norm = raw_num * 1000.0
        out.update(
            {
                "remediation_status": "corrected_unit_thousand",
                "remediation_reason": "PDF header verified thousand PKR; value present on statement page window",
                "remediation_unit": "thousand",
                "remediation_unit_scale": "1000",
                "remediation_analysis_value_pkr": format_num(norm),
                "remediation_availability_status": "available",
                "remediation_normalized_from_original": format_num(raw_num),
                "evidence_ref_id": evid_id,
            }
        )
        unit_recon.append(
            {
                "reconciliation_id": f"UR_{oid}",
                "company": row["company_id"],
                "financial_year": row.get("financial_year"),
                "statement_type": row.get("statement_type"),
                "reporting_basis": basis,
                "metric": metric,
                "period_designation": period,
                "original_extracted_value": raw_text,
                "original_unit": row.get("unit"),
                "verified_source_unit": "thousand",
                "normalized_pkr_value": format_num(norm),
                "pdf_page_reference": str(evidence.get("evidence_page") or page),
                "pdf_path": pdf,
                "verification_status": "verified_corrected",
                "correction_reason": f"header={header[:80]}",
                "observation_id": oid,
            }
        )
        return out

    # Unresolved
    reason_bits = []
    if unit == "unknown":
        reason_bits.append("unit_not_verified_on_page")
    if not value_ok:
        reason_bits.append("value_not_found_on_page_window")
    if raw_num is None:
        reason_bits.append("unparseable_numeric")
    if unit not in {"unknown", "thousand"} and scale:
        reason_bits.append(f"unsupported_or_unchecked_unit={unit}")
    out.update(
        {
            "remediation_status": "unresolved_unit_unknown",
            "remediation_reason": ";".join(reason_bits) or "insufficient_evidence",
            "remediation_unit": unit if unit != "unknown" else "unknown",
            "remediation_unit_scale": "" if scale is None else str(scale),
            "remediation_analysis_value_pkr": "",
            "remediation_availability_status": "unit_unknown",
            "evidence_ref_id": evid_id,
        }
    )
    unit_recon.append(
        {
            "reconciliation_id": f"UR_{oid}",
            "company": row["company_id"],
            "financial_year": row.get("financial_year"),
            "statement_type": row.get("statement_type"),
            "reporting_basis": basis,
            "metric": metric,
            "period_designation": period,
            "original_extracted_value": raw_text,
            "original_unit": row.get("unit"),
            "verified_source_unit": unit,
            "normalized_pkr_value": "",
            "pdf_page_reference": str(page),
            "pdf_path": pdf,
            "verification_status": "unresolved",
            "correction_reason": out["remediation_reason"],
            "observation_id": oid,
        }
    )
    return out


def normalize_match(a: str, b: str) -> bool:
    def n(x: str) -> str:
        t = x.replace(",", "").replace(" ", "").strip()
        if t.startswith("(") and t.endswith(")"):
            t = t[1:-1].strip()
        if t.startswith("-"):
            t = t[1:]
        return t

    return n(a) == n(b)


def format_num(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.6f}".rstrip("0").rstrip(".")


def _parse_amount_token(raw: str) -> float | None:
    """Parse PDF amount token including parentheses negatives."""
    t = (raw or "").strip().replace(",", "")
    if t.startswith("(") and t.endswith(")"):
        t = "-" + t[1:-1].strip()
    return parse_float(t)


def build_luck_line_rebinds(
    obs: list[dict[str, str]],
    evidence_rows: list[dict[str, str]],
    unit_recon: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Add source-verified consolidated P&L rebind rows for note-id misextracts."""
    rebinds: list[dict[str, str]] = []
    done: set[tuple[str, str, int]] = set()
    for row in obs:
        metric = row.get("standardized_metric_name") or ""
        if not (
            row["company_id"] == "LUCK"
            and metric in LUCK_CONSOL_REBIND_LABELS
            and row.get("reporting_basis") == "consolidated"
            and row.get("period_designation") == "current"
            and is_note_reference_value(
                row.get("original_value_text") or "",
                parse_float(row.get("original_value_numeric")),
            )
        ):
            continue
        pdf = (row.get("source_pdf_relative_path") or "").replace("\\", "/")
        page = int(float(row["source_pdf_page_number"]))
        key = (metric, pdf, page)
        if key in done:
            continue
        done.add(key)
        pair = extract_luck_consol_line_pair(pdf, page, LUCK_CONSOL_REBIND_LABELS[metric])
        if not pair:
            continue
        year = row["financial_year"]
        template = base_remediation_fields(row)
        for period_name, raw_key in (
            ("current", "current_raw"),
            ("comparative", "comparative_raw"),
        ):
            raw = pair[raw_key]
            num = _parse_amount_token(raw)
            if num is None:
                continue
            rid = f"PHASE15_REBIND_LUCK_{year}_CONSOL_{metric}_{period_name}"
            evid = f"EV_{rid}"
            evidence_rows.append(
                {
                    "evidence_ref_id": evid,
                    "observation_id": rid,
                    "company_id": "LUCK",
                    "financial_year": year,
                    "pdf_path": pdf,
                    "source_page": str(page),
                    "evidence_page": str(page),
                    "header_quote": pair["header_quote"],
                    "detected_unit": "thousand",
                    "detected_scale": "1000",
                    "value_on_source_page": "yes",
                    "value_in_page_window": "yes",
                    "pdf_exists": "yes",
                    "rebind_note": f"label={pair.get('label')}; note={pair['note_text']}; {period_name}={raw}",
                }
            )
            new_row = deepcopy(template)
            new_row.update(
                {
                    "observation_id": rid,
                    "standardized_metric_name": metric,
                    "period_designation": period_name,
                    "original_value_text": raw,
                    "original_value_numeric": format_num(num),
                    "normalized_value_pkr": "",
                    "analysis_value_pkr": "",
                    "availability_status": "unit_unknown",
                    "unit": "unknown",
                    "unit_scale_factor": "",
                    "remediation_status": "corrected_value_rebind",
                    "remediation_reason": (
                        f"source-verified consol {metric} {period_name} rebound from PDF; "
                        "replaces quarantined note-id / misaligned column"
                    ),
                    "remediation_unit": "thousand",
                    "remediation_unit_scale": "1000",
                    "remediation_analysis_value_pkr": format_num(num * 1000.0),
                    "remediation_availability_status": "available",
                    "remediation_normalized_from_original": format_num(num),
                    "evidence_ref_id": evid,
                    "quarantine_flag": "no",
                    "source_observation_id": row["observation_id"],
                    "is_phase15_rebind_row": "yes",
                    "notes": (row.get("notes") or "") + f";phase15_rebind_{metric}_{period_name}",
                }
            )
            rebinds.append(new_row)
            unit_recon.append(
                {
                    "reconciliation_id": f"UR_{rid}",
                    "company": "LUCK",
                    "financial_year": year,
                    "statement_type": row.get("statement_type"),
                    "reporting_basis": "consolidated",
                    "metric": metric,
                    "period_designation": period_name,
                    "original_extracted_value": raw,
                    "original_unit": "unknown",
                    "verified_source_unit": "thousand",
                    "normalized_pkr_value": format_num(num * 1000.0),
                    "pdf_page_reference": str(page),
                    "pdf_path": pdf,
                    "verification_status": "verified_rebind",
                    "correction_reason": f"PDF {pair.get('label')} line after note id",
                    "observation_id": rid,
                }
            )
    return rebinds


def build_inventory(
    companies: list[dict[str, str]],
    before_obs: list[dict[str, str]],
    after_obs: list[dict[str, str]],
    ready: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    rows = []
    for c in companies:
        cid = c["company_id"]
        b = [r for r in before_obs if r["company_id"] == cid]
        a = [r for r in after_obs if r["company_id"] == cid]
        bu = [r for r in b if is_usable(r)]
        au = [r for r in a if rem_usable(r)]
        by = sorted({int(float(r["financial_year"])) for r in bu if r.get("financial_year")})
        ay = sorted({int(float(r["financial_year"])) for r in au if r.get("financial_year")})
        rdy = ready.get(cid, {})
        rows.append(
            {
                "company_id": cid,
                "ticker": c.get("ticker") or cid,
                "company_name": c.get("company_name") or "",
                "industry": c.get("sector") or c.get("industry") or "",
                "dataset_source": c.get("dataset_source") or "",
                "research_shell": "yes" if cid == "ADMM" else "no",
                "obs_before": str(len(b)),
                "obs_after": str(len(a)),
                "usable_current_before": str(len(bu)),
                "usable_current_after": str(len(au)),
                "years_usable_before": ";".join(str(y) for y in by),
                "years_usable_after": ";".join(str(y) for y in ay),
                "consec_usable_before": str(consecutive_years(by)),
                "consec_usable_after": str(consecutive_years(ay)),
                "canonical_overall": rdy.get("overall_readiness") or "",
                "canonical_peer": rdy.get("participate_peer_relative") or "",
                "canonical_cross": rdy.get("participate_cross_statement") or "",
                "canonical_hist": rdy.get("participate_historical") or "",
                "canonical_evidence": rdy.get("participate_evidence_explanations") or "",
                "phase15_justifies_peer_review": "yes"
                if cid in {"ILP", "LUCK"} and consecutive_years(ay) >= 2 and len(au) > 0
                else "no",
                "phase15_justifies_hist_review": "yes"
                if cid in {"ILP", "LUCK"} and consecutive_years(ay) >= 2
                else "no",
                "phase15_justifies_cross_review": "yes" if cid in {"ILP", "LUCK"} and len(au) > 0 else "no",
                "eligibility_auto_changed": "no",
                "notes": "ADMM excluded shell"
                if cid == "ADMM"
                else ("unit remediation applied" if cid in TARGET_UNIT_FIX else ""),
            }
        )
    return rows


def shadow_eligibility(inv: list[dict[str, str]], ready: dict[str, dict[str, str]]) -> list[dict[str, str]]:
    """Report-only eligibility shadow; does not mutate Phase 13/14."""
    rows = []
    for r in inv:
        cid = r["company_id"]
        rd = ready.get(cid, {})
        usable_after = int(r["usable_current_after"] or 0)
        consec = int(r["consec_usable_after"] or 0)
        # Conservative shadow: evidence if any obs; cross if usable; hist if consec>=2; peer needs industry n (not auto)
        shadow_evidence = "yes" if cid != "ADMM" and (usable_after > 0 or int(r["obs_after"] or 0) > 0) else "no"
        if cid == "ADMM":
            shadow_evidence = "no"
        shadow_cross = "yes" if usable_after > 0 else "no"
        shadow_hist = "yes" if consec >= 2 else "no"
        # Peer: only flag "candidate_for_review" — do not set yes automatically
        shadow_peer = "candidate_for_review" if r["phase15_justifies_peer_review"] == "yes" else rd.get(
            "participate_peer_relative", "no"
        )
        rows.append(
            {
                "company_id": cid,
                "frozen_peer": rd.get("participate_peer_relative"),
                "frozen_cross": rd.get("participate_cross_statement"),
                "frozen_hist": rd.get("participate_historical"),
                "frozen_evidence": rd.get("participate_evidence_explanations"),
                "shadow_peer": shadow_peer,
                "shadow_cross": shadow_cross if cid != "ADMM" else "no",
                "shadow_hist": shadow_hist if cid != "ADMM" else "no",
                "shadow_evidence": shadow_evidence,
                "auto_eligibility_changed": "no",
                "comment": "shadow only; Phase13/14 not regenerated",
            }
        )
    return rows


def run_validations(
    before: list[dict[str, str]],
    after: list[dict[str, str]],
    companies: list[dict[str, str]],
    quarantine: list[dict[str, str]],
) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"check_id": name, "status": status, "detail": detail})

    cos = {c["company_id"] for c in companies}
    add("company_set_34", "pass" if len(cos) == 34 else "fail", str(len(cos)))
    add("admm_present", "pass" if "ADMM" in cos else "fail", "ADMM in companies")
    add("pso_not_in_universe", "pass" if "PSO" not in cos else "fail", "PSO excluded")

    # No scaling of 31.1
    bad_scale = [
        r
        for r in after
        if (r.get("original_value_text") or "").strip() == "31.1"
        and (r.get("remediation_analysis_value_pkr") or "").strip() not in {"", "None"}
        and r.get("quarantine_flag") != "yes"
        and r.get("is_phase15_rebind_row") != "yes"
    ]
    add("luck_note_ref_not_scaled", "pass" if not bad_scale else "fail", f"bad={len(bad_scale)}")

    q_notes = [q for q in quarantine if q["quarantine_reason"] == "note_reference_not_revenue"]
    add("luck_note_quarantine_count", "pass" if len(q_notes) >= 4 else "fail", f"n={len(q_notes)}")

    # Duplicate observation ids
    ids = [r["observation_id"] for r in after]
    dup = [i for i, c in Counter(ids).items() if c > 1]
    add("no_duplicate_observation_ids", "pass" if not dup else "fail", f"dups={dup[:5]}")

    # Corrected rows must have evidence + pdf page
    corrected = [
        r
        for r in after
        if r.get("remediation_status") in {"corrected_unit_thousand", "corrected_value_rebind"}
    ]
    missing_ev = [r["observation_id"] for r in corrected if not r.get("evidence_ref_id")]
    add("corrected_have_evidence", "pass" if not missing_ev else "fail", f"missing={len(missing_ev)}")

    missing_page = [
        r["observation_id"]
        for r in corrected
        if not (r.get("source_pdf_page_number") or "").strip()
    ]
    add("corrected_have_pdf_page", "pass" if not missing_page else "fail", f"missing={len(missing_page)}")

    # Thousand scale sanity
    bad_scale2 = [
        r
        for r in corrected
        if r.get("remediation_status") == "corrected_unit_thousand"
        and r.get("remediation_unit_scale") != "1000"
    ]
    add("thousand_scale_1000", "pass" if not bad_scale2 else "fail", f"n={len(bad_scale2)}")

    # Preserve already normalized counts for non-target companies
    before_non = sum(1 for r in before if r["company_id"] not in TARGET_UNIT_FIX and is_usable(r))
    after_non = sum(
        1
        for r in after
        if r["company_id"] not in TARGET_UNIT_FIX and rem_usable(r) and r.get("is_phase15_rebind_row") != "yes"
    )
    # after may equal before for non-target
    add(
        "non_target_usable_preserved",
        "pass" if after_non == before_non else "fail",
        f"before={before_non} after={after_non}",
    )

    # Original vs corrected count: after >= before (rebinds add rows); frozen ids retained
    before_ids = {r["observation_id"] for r in before}
    after_ids = {r["observation_id"] for r in after}
    missing_orig = before_ids - after_ids
    add("all_original_ids_retained", "pass" if not missing_orig else "fail", f"missing={len(missing_orig)}")

    # Financial year validity
    bad_years = [
        r["observation_id"]
        for r in after
        if r.get("financial_year") and not (2000 <= int(float(r["financial_year"])) <= 2030)
    ]
    add("financial_year_range", "pass" if not bad_years else "fail", f"n={len(bad_years)}")

    # Reporting basis preserved on passthrough/corrected (not blanked)
    blank_basis = [
        r["observation_id"]
        for r in after
        if r["company_id"] in TARGET_UNIT_FIX and not (r.get("reporting_basis") or "").strip()
    ]
    add("reporting_basis_preserved", "pass" if not blank_basis else "fail", f"n={len(blank_basis)}")

    # detect_unit unicode smoke
    u1 = detect_unit("(Rupees ‘000)")
    u2 = detect_unit("(PKR in ‘000’)")
    add("unicode_unit_detect", "pass" if u1[0] == "thousand" and u2[0] == "thousand" else "fail", f"{u1}/{u2}")

    # Unknown remains unknown when unresolved
    unresolved = [r for r in after if r.get("remediation_status") == "unresolved_unit_unknown"]
    leaked = [r for r in unresolved if (r.get("remediation_analysis_value_pkr") or "").strip()]
    add("unresolved_not_normalized", "pass" if not leaked else "fail", f"n={len(leaked)}")

    # Schema compat: required columns present
    required = {
        "observation_id",
        "company_id",
        "financial_year",
        "reporting_basis",
        "standardized_metric_name",
        "original_value_text",
        "period_designation",
    }
    missing_cols = required - set(after[0].keys()) if after else required
    add("schema_compat_core_fields", "pass" if not missing_cols else "fail", str(missing_cols))

    add("admm_zero_obs", "pass" if sum(1 for r in after if r["company_id"] == "ADMM") == 0 else "fail", "ADMM obs")

    return checks


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    before = read_csv(EXPANDED_OBS)
    companies = read_csv(EXPANDED_COS)
    ready_rows = read_csv(READY)
    ready = {r["company_id"]: r for r in ready_rows}

    evidence_rows: list[dict[str, str]] = []
    unit_recon: list[dict[str, str]] = []
    quarantine_rows: list[dict[str, str]] = []

    after: list[dict[str, str]] = []
    for row in before:
        if row["company_id"] in TARGET_UNIT_FIX:
            after.append(process_ilp_luck_row(row, evidence_rows, unit_recon, quarantine_rows))
        else:
            after.append(base_remediation_fields(row))

    rebinds = build_luck_line_rebinds(before, evidence_rows, unit_recon)
    after.extend(rebinds)

    # Counts
    ilp_corr = sum(
        1
        for r in after
        if r["company_id"] == "ILP" and r.get("remediation_status") == "corrected_unit_thousand"
    )
    luck_corr_unit = sum(
        1
        for r in after
        if r["company_id"] == "LUCK" and r.get("remediation_status") == "corrected_unit_thousand"
    )
    luck_rebind = sum(
        1
        for r in after
        if r["company_id"] == "LUCK" and r.get("remediation_status") == "corrected_value_rebind"
    )
    luck_q_rev = sum(
        1
        for q in quarantine_rows
        if q["company_id"] == "LUCK"
        and q["metric"] == "revenue"
        and "note_reference" in q["quarantine_reason"]
    )
    luck_q_note_all = sum(
        1 for q in quarantine_rows if q["company_id"] == "LUCK" and "note_reference" in q["quarantine_reason"]
    )
    luck_q_all = sum(1 for q in quarantine_rows if q["company_id"] == "LUCK")
    unresolved = sum(1 for r in after if r.get("remediation_status") == "unresolved_unit_unknown")
    source_verified = ilp_corr + luck_corr_unit + luck_rebind

    usable_cos_before = len({r["company_id"] for r in before if is_usable(r)})
    usable_cos_after = len({r["company_id"] for r in after if rem_usable(r)})
    usable_obs_before = sum(1 for r in before if is_usable(r))
    usable_obs_after = sum(1 for r in after if rem_usable(r))

    inv = build_inventory(companies, before, after, ready)
    elig = shadow_eligibility(inv, ready)

    # Coverage
    coverage = []
    for r in inv:
        coverage.append(
            {
                "company_id": r["company_id"],
                "years_usable_before": r["years_usable_before"],
                "years_usable_after": r["years_usable_after"],
                "consec_before": r["consec_usable_before"],
                "consec_after": r["consec_usable_after"],
                "usable_obs_before": r["usable_current_before"],
                "usable_obs_after": r["usable_current_after"],
            }
        )

    # Indicator availability (simple): revenue/assets/equity/ocf usable current after
    indicators = []
    metrics = [
        "revenue",
        "gross_profit",
        "profit_after_tax",
        "total_assets",
        "equity",
        "operating_cash_flow",
        "total_liabilities",
    ]
    for c in companies:
        cid = c["company_id"]
        rows = [r for r in after if r["company_id"] == cid and rem_usable(r)]
        rec = {"company_id": cid}
        for m in metrics:
            rec[m] = "yes" if any(r.get("standardized_metric_name") == m for r in rows) else "no"
            rec[f"{m}_years"] = ";".join(
                sorted(
                    {
                        str(r["financial_year"])
                        for r in rows
                        if r.get("standardized_metric_name") == m
                    }
                )
            )
        indicators.append(rec)

    exclusions = [
        {
            "decision_id": "EX_ADMM_SHELL",
            "subject": "ADMM",
            "decision": "retain_excluded_shell",
            "in_expanded_34": "yes",
            "observations": "0",
            "reason": "no_local_annual_pdfs; no fabricated values",
            "detectors": "all_blocked",
        },
        {
            "decision_id": "EX_PSO_CATALOGUE_ONLY",
            "subject": "PSO",
            "decision": "catalogue_only_outcome_B",
            "in_expanded_34": "no",
            "observations": "not_merged",
            "reason": "expansion_gate_requires_revenue; BS/CF only in company_expansion extracts",
            "future_inclusion_conditions": "recover_PnL_revenue_with_pdf_evidence; pass_revenue_gate; readiness_recompute_in_new_versioned_dataset",
        },
        {
            "decision_id": "EX_LUCK_NOTE_REVENUE",
            "subject": "LUCK_consolidated_revenue_31.1",
            "decision": "quarantine_plus_pdf_rebind",
            "in_expanded_34": "yes",
            "observations": str(luck_q_rev),
            "reason": "note_reference_misextract; rebound only with verified PDF amounts",
            "detectors": "n/a",
        },
    ]

    quality = [
        {
            "issue_id": "Q_ADMM",
            "company_id": "ADMM",
            "severity": "high",
            "issue": "zero_pdfs_zero_observations",
            "status": "documented_excluded_shell",
        },
        {
            "issue_id": "Q_PSO",
            "company_id": "PSO",
            "severity": "medium",
            "issue": "catalogue_only_missing_pnl",
            "status": "documented_outcome_B",
        },
        {
            "issue_id": "Q_LUCK_NOTE",
            "company_id": "LUCK",
            "severity": "high",
            "issue": "consol_revenue_note_reference",
            "status": f"quarantined={luck_q_rev}; rebound={luck_rebind}",
        },
        {
            "issue_id": "Q_UNRESOLVED_UNITS",
            "company_id": "ILP;LUCK",
            "severity": "medium",
            "issue": "unresolved_unit_unknown_after_stage_b",
            "status": f"count={unresolved}",
        },
        {
            "issue_id": "Q_RESIDUAL_OTHER",
            "company_id": "ACPL;CHCC;FML;GATM",
            "severity": "low",
            "issue": "residual_unit_unknown_outside_stage_b_primary_scope",
            "status": "deferred_secondary_pass",
        },
    ]

    checks = run_validations(before, after, companies, quarantine_rows)

    before_after = [
        {
            "metric": "expanded_companies",
            "before": "34",
            "after": "34",
        },
        {
            "metric": "usable_companies_abs_pkr_current",
            "before": str(usable_cos_before),
            "after": str(usable_cos_after),
        },
        {
            "metric": "usable_observations_abs_pkr_current",
            "before": str(usable_obs_before),
            "after": str(usable_obs_after),
        },
        {
            "metric": "ILP_unit_corrections",
            "before": "0",
            "after": str(ilp_corr),
        },
        {
            "metric": "LUCK_unit_corrections",
            "before": "0",
            "after": str(luck_corr_unit),
        },
        {
            "metric": "LUCK_revenue_quarantined_note_ref",
            "before": "0",
            "after": str(luck_q_rev),
        },
        {
            "metric": "LUCK_revenue_rebind_rows",
            "before": "0",
            "after": str(luck_rebind),
        },
        {
            "metric": "source_verified_corrections",
            "before": "0",
            "after": str(source_verified),
        },
        {
            "metric": "unresolved_unit_observations",
            "before": str(sum(1 for r in before if r["company_id"] in TARGET_UNIT_FIX and r.get("availability_status") == "unit_unknown")),
            "after": str(unresolved),
        },
        {
            "metric": "frozen_peer_eligible",
            "before": "23",
            "after": "23_unchanged_auto",
        },
        {
            "metric": "frozen_cross_eligible",
            "before": "31",
            "after": "31_unchanged_auto",
        },
        {
            "metric": "frozen_historical_eligible",
            "before": "25",
            "after": "25_unchanged_auto",
        },
        {
            "metric": "frozen_evidence_eligible",
            "before": "33",
            "after": "33_unchanged_auto",
        },
    ]

    # Write artefacts
    write_csv(OUT / "corrected_observations.csv", after)
    write_csv(OUT / "unit_reconciliation.csv", unit_recon)
    write_csv(OUT / "luck_misextraction_quarantine.csv", quarantine_rows)
    write_csv(OUT / "source_evidence.csv", evidence_rows)
    write_csv(OUT / "corrected_company_inventory.csv", inv)
    write_csv(OUT / "company_year_coverage.csv", coverage)
    write_csv(OUT / "indicator_availability.csv", indicators)
    write_csv(OUT / "company_eligibility.csv", elig)
    write_csv(OUT / "exclusion_decisions.csv", exclusions)
    write_csv(OUT / "data_quality_issues.csv", quality)
    write_csv(OUT / "validation_checks.csv", checks)
    write_csv(OUT / "before_after_comparison.csv", before_after)

    manifest = {
        "version": VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "inputs": {
            "expanded_observations": {
                "path": str(EXPANDED_OBS.relative_to(ROOT)).replace("\\", "/"),
                "sha256": sha256_file(EXPANDED_OBS),
                "rows": len(before),
            },
            "expanded_companies": {
                "path": str(EXPANDED_COS.relative_to(ROOT)).replace("\\", "/"),
                "sha256": sha256_file(EXPANDED_COS),
                "rows": len(companies),
            },
            "canonical_readiness": {
                "path": str(READY.relative_to(ROOT)).replace("\\", "/"),
                "sha256": sha256_file(READY),
            },
        },
        "outputs_dir": str(OUT.relative_to(ROOT)).replace("\\", "/"),
        "counts": {
            "ilp_unit_corrected": ilp_corr,
            "luck_unit_corrected": luck_corr_unit,
            "luck_revenue_note_quarantined": luck_q_rev,
            "luck_note_reference_quarantined_all_metrics": luck_q_note_all,
            "luck_quarantine_all": luck_q_all,
            "luck_rebind_rows": luck_rebind,
            "source_verified_corrections": source_verified,
            "unresolved_unit_observations": unresolved,
            "usable_companies_before": usable_cos_before,
            "usable_companies_after": usable_cos_after,
            "usable_observations_before": usable_obs_before,
            "usable_observations_after": usable_obs_after,
            "validation_pass": sum(1 for c in checks if c["status"] == "pass"),
            "validation_fail": sum(1 for c in checks if c["status"] == "fail"),
        },
        "frozen_eligibility_unchanged": {
            "peer": 23,
            "cross": 31,
            "historical": 25,
            "evidence": 33,
        },
        "safety": {
            "phase4_14_modified": False,
            "raw_pdfs_modified": False,
            "original_observation_csvs_modified": False,
            "pso_added_to_universe": False,
            "admm_fabricated": False,
        },
    }
    (OUT / "remediation_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Report
    fail_n = sum(1 for c in checks if c["status"] == "fail")
    report = f"""# Phase 15 Stage B – Completion Report

**Version:** `{VERSION}`  
**Generated (UTC):** `{manifest['generated_at_utc']}`  
**Output directory:** `data/processed/phase15_dataset_remediation/stage_b/`

## Safety

- Phase 4–14 outputs: **not modified**
- Original expanded observation CSV: **not modified** (SHA256 `{manifest['inputs']['expanded_observations']['sha256'][:16]}…`)
- Raw PDFs: **not modified**
- PSO: **not** added to the 34-company universe
- ADMM: retained as **excluded shell** (0 observations)

## Required counts

| # | Metric | Value |
|---|---|---:|
| 1 | ILP observations corrected (unit thousand) | **{ilp_corr}** |
| 2 | LUCK observations corrected (unit thousand) | **{luck_corr_unit}** |
| 3 | LUCK revenue observations quarantined (note reference) | **{luck_q_rev}** |
| 4 | Source-verified corrections (unit + rebind) | **{source_verified}** |
| 5 | Unresolved unit observations (ILP/LUCK after pass) | **{unresolved}** |
| 6 | Usable companies before → after | **{usable_cos_before} → {usable_cos_after}** |
| 7 | Usable current abs-PKR observations before → after | **{usable_obs_before} → {usable_obs_after}** |
| 8 | Validation | **{manifest['counts']['validation_pass']} pass / {fail_n} fail** |
| — | LUCK consol rebind rows added (revenue + cost_of_sales) | **{luck_rebind}** |
| — | LUCK note-reference quarantines (all metrics) | **{luck_q_note_all}** |
| — | LUCK quarantine rows (all reasons) | **{luck_q_all}** |

## What was done

1. **Unit parser:** `detect_unit` now recognizes Unicode left quote `‘` (U+2018) and `PKR in ‘000’` headers; regression tests in `scripts/phase15/test_detect_unit_unicode.py`.
2. **ILP / LUCK:** Each `unit_unknown` row was checked against its PDF statement page (±2). Normalized ×1000 only when header=thousand **and** value present; originals preserved in place.
3. **LUCK consol P&L note-ids:** Revenue `31.1` and cost_of_sales `31.2`/`29.2` current rows quarantined (never scaled). Column-misaligned comparatives quarantined. Source-verified current/comparative amounts rebound as new Phase 15 rows with evidence (revenue + cost_of_sales).
4. **ADMM / PSO:** Exclusion decisions recorded; no fabrication; PSO remains catalogue-only pending P&L/revenue recovery.

## Frozen detector eligibility (unchanged)

| Capability | Frozen eligible | Auto-changed? |
|---|---:|---|
| Peer-relative | 23 | **No** |
| Cross-statement | 31 | **No** |
| Historical | 25 | **No** |
| Evidence | 33 | **No** |

Shadow review flags (see `company_eligibility.csv`): ILP/LUCK may **justify** a future readiness revisit after this remediation, but Phase 13/14 findings were **not** regenerated.

## Validation detail

See `validation_checks.csv`.

## Remaining limitations

- Residual `unit_unknown` at ACPL/CHCC/FML/GATM **not** remediated in this primary Stage B pass (deferred).
- ADMM still has no PDFs.
- PSO still lacks recoverable P&L/revenue in expansion extracts.
- Peer *n* / basis rules were not re-run; shadow flags are advisory only.
- Unresolved ILP/LUCK rows (if any) remain unknown where page evidence was insufficient.

## Artefacts

- `corrected_observations.csv`
- `unit_reconciliation.csv`
- `luck_misextraction_quarantine.csv`
- `source_evidence.csv`
- `corrected_company_inventory.csv`
- `company_year_coverage.csv`
- `indicator_availability.csv`
- `company_eligibility.csv`
- `exclusion_decisions.csv`
- `data_quality_issues.csv`
- `validation_checks.csv`
- `before_after_comparison.csv`
- `remediation_manifest.json`
- `stage_b_completion_report.md` (this file)
"""
    (OUT / "stage_b_completion_report.md").write_text(report, encoding="utf-8")
    # Also copy summary name expected by plan
    (OUT / "remediation_report.md").write_text(report, encoding="utf-8")

    print(json.dumps(manifest["counts"], indent=2))
    print("validation_fail", fail_n)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
