"""End-to-end external report audit pipeline."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .detect import detect_metadata
    from .evidence import list_supported_entities, load_official_evidence
    from .extract_external import extract_external_claims
    from .pdf_ingest import extract_pdf_bytes, extract_pdf_text
    from .verify_external import verify_external_claims
except ImportError:  # running as a script from this folder
    from detect import detect_metadata
    from evidence import list_supported_entities, load_official_evidence
    from extract_external import extract_external_claims
    from pdf_ingest import extract_pdf_bytes, extract_pdf_text
    from verify_external import verify_external_claims


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def default_upload_dir() -> Path:
    return project_root() / "data" / "uploads"


def default_output_dir() -> Path:
    return project_root() / "data" / "verification" / "external"


def audit_text(
    text: str,
    *,
    source_name: str = "external_report",
    page_count: int | None = None,
    entity_hint: str | None = None,
    period_hint: str | None = None,
) -> dict[str, Any]:
    metadata = detect_metadata(text)
    company = metadata["company"]
    periods = metadata["periods"]

    entity = entity_hint or company.get("entity")
    primary_period = period_hint or periods.get("primary_period")

    if not entity:
        return {
            "ok": False,
            "stage": "company_detection",
            "error": "Could not identify a supported company in the uploaded report.",
            "supported_entities": list_supported_entities(),
            "detection": metadata,
            "source_name": source_name,
        }

    try:
        evidence = load_official_evidence(entity)
    except FileNotFoundError as exc:
        return {
            "ok": False,
            "stage": "evidence_retrieval",
            "error": str(exc),
            "detection": metadata,
            "source_name": source_name,
        }

    claims = extract_external_claims(
        text,
        default_period=primary_period,
        entity=entity,
    )

    verification = verify_external_claims(
        claims,
        evidence["cleaned"],
        evidence["metrics"],
        entity=entity,
    )

    summary = verification["summary"]
    total = summary["total_claims"] or 0
    trust = round(100.0 * summary["supported"] / total, 1) if total else None

    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_name": source_name,
        "page_count": page_count,
        "detection": metadata,
        "entity": entity,
        "primary_period": primary_period,
        "evidence_store": {
            "paths": evidence["paths"],
            "available_periods": evidence["available_periods"],
            "currency": evidence["currency"],
            "basis": evidence["basis"],
        },
        "claims": claims,
        "verification": verification,
        "trust_score": trust,
        "text_preview": text[:1500],
        "note": (
            "External report claims were extracted without relying on FinSight-generated "
            "evidence citations. Verification uses official filing evidence already stored "
            "in FinSight (cleaned facts + computed metrics)."
        ),
    }


def audit_report_file(
    path: Path,
    *,
    entity_hint: str | None = None,
    period_hint: str | None = None,
    max_pages: int | None = None,
    save: bool = True,
) -> dict[str, Any]:
    extracted = extract_pdf_text(path, max_pages=max_pages)
    result = audit_text(
        extracted["text"],
        source_name=extracted["source_name"],
        page_count=extracted["page_count"],
        entity_hint=entity_hint,
        period_hint=period_hint,
    )
    result["ingest"] = {
        "pages_read": extracted["pages_read"],
        "char_count": extracted["char_count"],
        "source_path": extracted["source_path"],
    }
    if save and result.get("ok"):
        out = save_audit_result(result, source_stem=Path(extracted["source_name"]).stem)
        result["output_path"] = str(out)
    return result


# Align with Flask app.config["MAX_CONTENT_LENGTH"] (32 MiB). Refuse oversized
# payloads even when this helper is called outside the HTTP layer.
MAX_UPLOAD_BYTES = 32 * 1024 * 1024


def audit_report_bytes(
    data: bytes,
    *,
    filename: str,
    entity_hint: str | None = None,
    period_hint: str | None = None,
    max_pages: int | None = None,
    save: bool = True,
) -> dict[str, Any]:
    safe_name = Path(filename).name
    if not safe_name or not safe_name.lower().endswith(".pdf"):
        return {
            "ok": False,
            "error": "Only PDF uploads are supported.",
            "stage": "input",
        }
    if data is None:
        return {"ok": False, "error": "Empty upload.", "stage": "input"}
    if len(data) > MAX_UPLOAD_BYTES:
        return {
            "ok": False,
            "error": (
                f"PDF exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit "
                f"({len(data)} bytes received)."
            ),
            "stage": "input",
        }

    upload_dir = default_upload_dir()
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_upload = upload_dir / safe_name
    saved_upload.write_bytes(data)

    try:
        extracted = extract_pdf_bytes(data, filename=safe_name, max_pages=max_pages)
    except Exception as exc:  # noqa: BLE001 — surface ingest failures honestly
        return {
            "ok": False,
            "error": f"Could not read PDF: {exc}",
            "stage": "pdf_ingest",
            "ingest": {"saved_upload": str(saved_upload)},
            "source_name": safe_name,
        }

    result = audit_text(
        extracted["text"],
        source_name=safe_name,
        page_count=extracted.get("page_count"),
        entity_hint=entity_hint,
        period_hint=period_hint,
    )
    result["ingest"] = {
        "pages_read": extracted["pages_read"],
        "char_count": extracted["char_count"],
        "saved_upload": str(saved_upload),
    }
    if save and result.get("ok"):
        out = save_audit_result(result, source_stem=Path(safe_name).stem)
        result["output_path"] = str(out)
    return result


def save_audit_result(result: dict[str, Any], *, source_stem: str) -> Path:
    out_dir = default_output_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = out_dir / f"{source_stem}_audit_{stamp}.json"
    # Avoid storing giant nested duplicates if any
    serializable = dict(result)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(serializable, fh, indent=2)
        fh.write("\n")
    return out
