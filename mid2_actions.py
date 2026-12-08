"""Live Mid-2 actions for the Flask UI: external PDF audit + demo error injection.

Does not overwrite the saved Mid-2 gold outputs under data/claims or
data/verification (except optional audit result JSON under verification/external).
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

import mid2_web

ROOT = Path(__file__).resolve().parent
FINAL_ROOT = ROOT / "FinSight Final iteration"
REPORTS_DIR = FINAL_ROOT / "data" / "reports"


def _ensure_import_paths() -> None:
    # FINAL_ROOT enables `external_audit.*`; initial_verification enables `verify` / `rules`.
    for path in (FINAL_ROOT, FINAL_ROOT / "initial_verification"):
        text = str(path)
        if text not in sys.path:
            sys.path.insert(0, text)


def list_sample_pdfs() -> list[dict[str, str]]:
    if not REPORTS_DIR.is_dir():
        return []
    return [
        {"name": path.name, "path": str(path.relative_to(ROOT))}
        for path in sorted(REPORTS_DIR.glob("*.pdf"))
    ]


def _ui_rows_from_verification(
    claims_doc: dict[str, Any],
    verification: dict[str, Any],
    report_text: str,
    *,
    generation_mode: str = "template",
    demo_action: str | None = None,
) -> dict[str, Any]:
    results = verification.get("results") or []
    summary = verification.get("summary") or {}
    total = int(summary.get("total_claims") or len(results) or 0)
    supported = int(summary.get("supported") or 0)
    # Claim support rate (supported / claims), not the coverage-adjusted report Trust Score.
    trust = round(100.0 * supported / total, 1) if total else None
    evidence_status = mid2_web.status_by_evidence(results)
    status_by_claim = {row.get("claim_id"): row for row in results}

    claim_rows = []
    for claim in claims_doc.get("claims") or []:
        cid = claim.get("claim_id")
        status_row = status_by_claim.get(cid) or {}
        claim_rows.append(
            {
                "claim_id": cid,
                "metric": claim.get("metric"),
                "claimed_display": mid2_web.fmt_claim_value(
                    claim.get("claimed_value"), claim.get("unit") or ""
                ),
                "period": claim.get("period"),
                "value_basis": claim.get("value_basis") or "—",
                "source_filing": claim.get("source_filing") or "—",
                "comparison_period": claim.get("comparison_period") or "—",
                "evidence_id": claim.get("evidence_id"),
                "status": status_row.get("status", "—"),
                "verification_mode": status_row.get("verification_mode") or "generation",
            }
        )

    verify_rows = mid2_web._verify_rows(results)

    snapshot: dict[str, dict] = {}
    for row in results:
        key = row.get("metric_key") or row.get("metric")
        snapshot.setdefault(key, {})[row.get("period")] = {
            "v": row.get("verified_value"),
            "status": row.get("status"),
            "id": (row.get("evidence_ids") or [None])[0],
            "page": row.get("pdf_page"),
            "src": row.get("source"),
        }

    cleaned = json.loads(mid2_web.CLEAN_JSON.read_text(encoding="utf-8"))
    metrics = json.loads(mid2_web.METRICS_JSON.read_text(encoding="utf-8"))

    return {
        "available": True,
        "demo_action": demo_action,
        "snapshot": snapshot,
        "company": {
            "ticker": metrics.get("entity") or "CO",
            "name": metrics.get("name") or "Company",
            "currency": metrics.get("currency") or cleaned.get("currency") or "PKR",
            "basis": metrics.get("basis") or cleaned.get("basis") or "consolidated",
            "period_kind": metrics.get("period_kind") or "annual",
            "comparison": metrics.get("comparison") or "FY2025 vs FY2024",
        },
        "headline": metrics.get("headline_fy2025") or {},
        "dual_basis_fy2024": mid2_web._dual_basis_summary(metrics),
        "summary": {
            "total_claims": summary.get("total_claims", len(results)),
            "supported": summary.get("supported", 0),
            "contradicted": summary.get("contradicted", 0),
            "unverifiable": summary.get("unverifiable", 0),
            "temporal_flags": summary.get("temporal_flags", 0),
            "trust_score": trust,
        },
        "generation_summary": {
            "total_claims": summary.get("total_claims", len(results)),
            "supported": summary.get("supported", 0),
            "contradicted": summary.get("contradicted", 0),
            "unverifiable": summary.get("unverifiable", 0),
            "trust_score": trust,
        },
        "independent_verification_available": False,
        "report": {
            "text": report_text,
            "html": mid2_web.highlight_report(report_text, evidence_status),
            "generation_mode": generation_mode,
            "filename": mid2_web.REPORT_TXT.name,
        },
        "claims": claim_rows,
        "verification": verify_rows,
        "generation_verification": verify_rows,
        "unresolved": mid2_web.unresolved_rows(results),
        "restatement_diffs": mid2_web.restatement_diff_rows(
            json.loads(mid2_web.REFERENCE_JSON.read_text(encoding="utf-8"))
            if mid2_web.REFERENCE_JSON.exists()
            else None
        ),
        "evidence": mid2_web.build_evidence_rows(cleaned, metrics),
        "paths": {
            "report": str(mid2_web.REPORT_TXT.relative_to(ROOT)),
            "claims": str(mid2_web.CLAIMS_JSON.relative_to(ROOT)),
            "cleaned": str(mid2_web.CLEAN_JSON.relative_to(ROOT)),
            "metrics": str(mid2_web.METRICS_JSON.relative_to(ROOT)),
            "verification": str(mid2_web.VERIFY_JSON.relative_to(ROOT)),
        },
    }


def format_audit_result(result: dict[str, Any]) -> dict[str, Any]:
    """Shape external_audit pipeline output for the Flask mid2 UI."""
    if not result.get("ok"):
        return {
            "ok": False,
            "error": result.get("error") or "Audit failed",
            "stage": result.get("stage"),
            "detection": result.get("detection") or {},
            "supported_entities": result.get("supported_entities") or [],
            "source_name": result.get("source_name"),
        }

    verification = result.get("verification") or {}
    summary = verification.get("summary") or {}
    company = ((result.get("detection") or {}).get("company") or {})
    rows = []
    for row in verification.get("results") or []:
        rows.append(
            {
                "claim_id": row.get("claim_id"),
                "metric": row.get("metric"),
                "period": row.get("period"),
                "claimed_display": mid2_web.fmt_claim_value(
                    row.get("claimed_value"), row.get("unit") or ""
                ),
                "verified_display": mid2_web.fmt_claim_value(
                    row.get("verified_value"), row.get("unit") or ""
                ),
                "unit": row.get("unit"),
                "status": row.get("status"),
                "evidence_ids": row.get("evidence_ids") or [],
                "reason": row.get("reason"),
                "temporal_ok": bool((row.get("temporal_check") or {}).get("passed")),
            }
        )

    return {
        "ok": True,
        "source_name": result.get("source_name"),
        "entity": result.get("entity") or company.get("entity"),
        "primary_period": result.get("primary_period"),
        "trust_score": result.get("trust_score"),
        "page_count": result.get("page_count"),
        "output_path": result.get("output_path"),
        "note": result.get("note"),
        "detection": result.get("detection") or {},
        "evidence_store": result.get("evidence_store") or {},
        "ingest": result.get("ingest") or {},
        "summary": {
            "total_claims": summary.get("total_claims", 0),
            "supported": summary.get("supported", 0),
            "contradicted": summary.get("contradicted", 0),
            "unverifiable": summary.get("unverifiable", 0),
        },
        "claims": result.get("claims") or [],
        "verification": rows,
        "text_preview": result.get("text_preview") or "",
    }


def run_external_audit(
    *,
    file_bytes: bytes | None = None,
    filename: str | None = None,
    sample_name: str | None = None,
    demo_narrative: bool = False,
    entity_hint: str | None = None,
    period_hint: str | None = None,
    save: bool = True,
) -> dict[str, Any]:
    _ensure_import_paths()
    from external_audit.pipeline import (  # noqa: WPS433
        MAX_UPLOAD_BYTES,
        audit_report_bytes,
        audit_report_file,
        audit_text,
        save_audit_result,
    )

    entity = (entity_hint or "").strip().upper() or None
    period = (period_hint or "").strip() or None

    if demo_narrative:
        demo = (
            "The company reported consolidated revenue of PKR 80.4 billion in FY2025, "
            "compared with PKR 67.5 billion in FY2024. "
            "Revenue growth in FY2025 versus FY2024 was 19.15%. "
            "Gross profit margin was 27.88% in FY2025. Net profit margin was 13.73% in FY2025. "
            "The debt-to-equity ratio was 0.55x in FY2025 and the current ratio was 2.68x in FY2025."
        )
        result = audit_text(
            demo,
            source_name="demo_external_narrative.txt",
            entity_hint=entity or "SYS",
            period_hint=period or "FY2025",
        )
        if save and result.get("ok"):
            result["output_path"] = str(
                save_audit_result(result, source_stem="demo_external_narrative")
            )
        return format_audit_result(result)

    if sample_name:
        path = REPORTS_DIR / Path(sample_name).name
        if not path.is_file():
            return {
                "ok": False,
                "error": f"Sample PDF not found: {sample_name}",
                "stage": "sample_lookup",
            }
        result = audit_report_file(
            path,
            entity_hint=entity,
            period_hint=period,
            save=save,
        )
        return format_audit_result(result)

    if file_bytes is None or not filename:
        return {
            "ok": False,
            "error": "Upload a PDF, choose a sample filing, or run the demo narrative.",
            "stage": "input",
        }

    safe_name = Path(filename).name
    if not safe_name.lower().endswith(".pdf"):
        return {
            "ok": False,
            "error": "Only PDF uploads are supported.",
            "stage": "input",
        }

    # Explicit size guard (also enforced in audit_report_bytes / Flask MAX_CONTENT_LENGTH).
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        return {
            "ok": False,
            "error": (
                f"PDF exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit "
                f"({len(file_bytes)} bytes received)."
            ),
            "stage": "input",
        }

    result = audit_report_bytes(
        file_bytes,
        filename=safe_name,
        entity_hint=entity,
        period_hint=period,
        max_pages=60,
        save=save,
    )
    return format_audit_result(result)


_NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def _pick_numeric_target(claims: list[dict[str, Any]]) -> dict[str, Any] | None:
    preference = ("RevenueGrowth", "NetProfitMargin", "GrossProfitMargin", "Revenue", "NetIncome")
    for key in preference:
        for claim in claims:
            if claim.get("metric_key") == key and claim.get("claimed_value") is not None:
                return claim
    return None


def _swap_span_number(report_text: str, claim: dict[str, Any], new_number: str) -> str:
    span = (claim.get("span_in_sentence") or {}).get("text") or ""
    if not span or span not in report_text:
        return report_text
    new_span = _NUMBER_RE.sub(new_number, span, count=1)
    return report_text.replace(span, new_span, 1)


def run_demo_error(action: str, company: str | None = None,
                   period: str | None = None) -> dict[str, Any]:
    """Inject a numeric or temporal error into one company-year's claims and re-verify live.

    Works for any generated company-year (default: SYS FY2025). The saved JSON files on
    disk are never modified: the edit is made on in-memory copies, and verification runs
    with that company's RunContext active.
    """
    action = (action or "").strip().lower()
    if action not in {"numeric", "temporal"}:
        raise ValueError("Unsupported demo error. Use 'numeric' or 'temporal'.")

    bundle = mid2_web.load_bundle(company, period)  # raises for ineligible / not generated
    ticker = bundle["request"]["company"]
    period_u = bundle["request"]["period"]
    paths = mid2_web.bundle_paths(ticker, period_u)

    _ensure_import_paths()
    from run_context import company_context, using_context  # noqa: WPS433
    from verify import verify_claims_document  # noqa: WPS433
    from logical import apply_logical_flags, check_logical_consistency  # noqa: WPS433

    claims_doc = copy.deepcopy(json.loads(paths["claims"].read_text(encoding="utf-8")))
    cleaned = json.loads(paths["cleaned"].read_text(encoding="utf-8"))
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    report_text = paths["report_txt"].read_text(encoding="utf-8")
    claims = claims_doc.get("claims") or []

    target = _pick_numeric_target(claims)
    if target is None:
        raise ValueError(f"{ticker} {period_u}: no numeric claim available to alter for the demo.")
    label = target.get("metric") or target.get("metric_key")

    if action == "numeric":
        old_value = float(target["claimed_value"])
        new_value = round(old_value * 1.5 + 10.0, 2)
        target["claimed_value"] = new_value
        report_text = _swap_span_number(report_text, target, f"{new_value:g}")
        note = (
            f"Injected calculation error: {label} claim changed from {old_value:g} to "
            f"{new_value:g}. The verifier should mark it Contradicted."
        )
    else:
        current = bundle["company"]["period"]
        year = int(current.replace("FY", ""))
        wrong_period = f"FY{year - 1}"
        target["period"] = wrong_period
        sentence = target.get("sentence") or ""
        eid = target.get("evidence_id") or ""
        if sentence and sentence in report_text:
            masked = sentence.replace(eid, "\x00") if eid else sentence
            edited = masked.replace(current, wrong_period).replace("\x00", eid)
            report_text = report_text.replace(sentence, edited, 1)
        note = (
            f"Injected temporal error: {label} claim period set to {wrong_period} while its "
            f"evidence ID remains {eid or 'the ' + current + ' figure'}. The verifier should "
            "flag the period mismatch."
        )

    company_meta = bundle["company"]
    ctx = company_context(
        ticker, period_u,
        name=company_meta.get("name") or ticker,
        prior_period=company_meta.get("prior_period"),
        basis=company_meta.get("basis") or "consolidated",
        tier=company_meta.get("tier"),
    )
    # Same claim set and logical checks as the pipeline's generation verification.
    numeric_doc = {**claims_doc, "claims": [c for c in claims if c.get("claimed_value") is not None]}
    from pdf_verify import apply_pdf_verification, verify_claims_against_pdf  # noqa: WPS433

    with using_context(ctx):
        verification = verify_claims_document(numeric_doc, cleaned, metrics)
        verification = apply_logical_flags(
            verification,
            check_logical_consistency(verification.get("results") or [], cleaned=cleaned),
        )
        # Live re-read of the original PDF for the edited claims (not a cached audit result).
        verification = apply_pdf_verification(
            verification, verify_claims_against_pdf(numeric_doc, cleaned, live=True))

    out = mid2_web.apply_verification(bundle, numeric_doc, verification, report_text)
    out["demo_action"] = action
    out["demo_note"] = note
    out["demo_target_claim"] = target.get("claim_id")
    return out
