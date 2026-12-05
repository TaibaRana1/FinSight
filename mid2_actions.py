"""Live Mid-2 actions for the Flask UI: external PDF audit + demo error injection.

Does not overwrite the saved Mid-2 gold outputs under data/claims or
data/verification (except optional audit result JSON under verification/external).
"""
from __future__ import annotations

import copy
import json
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
    total = int(summary.get("total_claims") or len(results) or 1)
    supported = int(summary.get("supported") or 0)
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
            "ticker": metrics.get("entity") or "SYS",
            "name": metrics.get("name") or "Systems Limited",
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
        audit_report_bytes,
        audit_report_file,
        audit_text,
        save_audit_result,
    )

    entity = (entity_hint or "").strip().upper() or None
    period = (period_hint or "").strip() or None

    if demo_narrative:
        demo = (
            "Systems Limited reported consolidated revenue of PKR 80.4 billion in FY2025, "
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

    result = audit_report_bytes(
        file_bytes,
        filename=safe_name,
        entity_hint=entity,
        period_hint=period,
        save=save,
    )
    return format_audit_result(result)


def run_demo_error(action: str) -> dict[str, Any]:
    """Inject a numeric or temporal error into Mid-2 claims and re-verify live.

    Saved gold JSON files on disk are never modified.
    """
    if not mid2_web.available():
        raise FileNotFoundError(
            "Mid-2 outputs missing: " + ", ".join(mid2_web.missing_files())
        )

    action = (action or "").strip().lower()
    if action not in {"numeric", "temporal"}:
        raise ValueError("Unsupported demo error. Use 'numeric' or 'temporal'.")

    _ensure_import_paths()
    from verify import verify_claims_document  # noqa: WPS433

    claims_doc = copy.deepcopy(
        json.loads(mid2_web.CLAIMS_JSON.read_text(encoding="utf-8"))
    )
    cleaned = json.loads(mid2_web.CLEAN_JSON.read_text(encoding="utf-8"))
    metrics = json.loads(mid2_web.METRICS_JSON.read_text(encoding="utf-8"))
    report_text = mid2_web.REPORT_TXT.read_text(encoding="utf-8")
    report_meta = (
        json.loads(mid2_web.REPORT_JSON.read_text(encoding="utf-8"))
        if mid2_web.REPORT_JSON.exists()
        else {}
    )

    target = None
    for claim in claims_doc.get("claims") or []:
        if claim.get("claim_id") == "C003" or claim.get("metric_key") == "RevenueGrowth":
            target = claim
            break
    if target is None:
        raise ValueError("No RevenueGrowth claim available to alter for the demo.")

    if action == "numeric":
        old_display = "19.15%"
        new_display = "50.0%"
        target["claimed_value"] = 50.0
        if old_display in report_text:
            report_text = report_text.replace(old_display, new_display, 1)
        else:
            # Fallback: rewrite the evidence-tagged growth figure if rounding text differs.
            eid = target.get("evidence_id") or "SYS-FY2025-RevenueGrowth"
            report_text = report_text.replace(
                f"[{eid}]",
                f"{new_display} [{eid}]",
                1,
            )
        note = (
            "Injected calculation error: Revenue growth claim changed to 50.0% "
            "(true computed value ~19.15%). Verifier should mark it Contradicted."
        )
    else:
        # Keep the FY2025 growth evidence citation/value, but label the claim as FY2024.
        target["period"] = "FY2024"
        report_text = report_text.replace(
            "Revenue growth in FY2025 versus FY2024 was 19.15% [SYS-FY2025-RevenueGrowth]",
            "Revenue growth in FY2024 versus FY2023 was 19.15% [SYS-FY2025-RevenueGrowth]",
            1,
        )
        note = (
            "Injected temporal error: growth claim period set to FY2024 while evidence "
            "ID remains SYS-FY2025-RevenueGrowth. Verifier should flag it Unverifiable."
        )

    verification = verify_claims_document(claims_doc, cleaned, metrics)
    bundle = _ui_rows_from_verification(
        claims_doc,
        verification,
        report_text,
        generation_mode=report_meta.get("generation_mode", "template"),
        demo_action=action,
    )
    bundle["demo_note"] = note
    return bundle
