"""High-level dossier builders for supported companies."""

from __future__ import annotations

from typing import Any

from platform_kernel.adapters.cause_identification import (
    adapt_cause_identification,
    causes_artefacts_available,
    causes_module_status_for_company,
    missing_artefacts as causes_missing,
)
from platform_kernel.adapters.ccai_peer import (
    adapt_ccai_peer,
    ccai_artefacts_available,
    ccai_module_status_for_company,
    missing_artefacts as ccai_missing,
)
from platform_kernel.adapters.mid2_sys_trust import (
    adapt_mid2_trust,
    default_trust_period,
    mid2_artefacts_available,
    mid2_artefacts_available_for,
    missing_artefacts as mid2_missing,
    missing_artefacts_for as mid2_missing_for,
)
from platform_kernel.dossier.assembler import assemble_dossier
from platform_kernel.identity import get_company, list_companies, require_company


def build_sys_trust_dossier() -> dict[str, Any]:
    """Backward-compatible SYS builder."""
    return build_company_dossier("SYS")


def build_company_dossier(company_id: str) -> dict[str, Any]:
    """Assemble dossier from available integrated adapters for a company."""
    company = require_company(company_id)
    cid = company.company_id

    findings: list[dict[str, Any]] = []
    provenance: dict[str, Any] = {"adapters": []}
    summaries: dict[str, Any] = {}
    analysis_run_ids: list[str] = []
    report_excerpt: str | None = None
    module_statuses: dict[str, dict[str, Any]] = {}

    # Mid-2 Trust (company-year artefacts: SYS gold or data/companies/<T>/<P>/).
    trust_lane = bool(company.lanes.get("mid2_trust")) or cid == "SYS"
    trust_period = default_trust_period(cid) if trust_lane else None
    if trust_lane and trust_period and mid2_artefacts_available_for(cid, trust_period):
        # Stable run id (no wall-clock) so dossier assembly is deterministic across calls.
        adapted = adapt_mid2_trust(
            company_id=cid,
            period=trust_period,
            analysis_run_id=f"mid2-trust::{cid}::{trust_period}",
            created_at="artefact-adapted",
        )
        findings.extend(adapted["findings"])
        provenance["adapters"].append(adapted["provenance"])
        summaries.update(adapted.get("summaries") or {})
        analysis_run_ids.append(adapted["analysis_run_id"])
        report_excerpt = adapted.get("report_excerpt")
        module_statuses["mid2_trust"] = {
            "module_id": "mid2_trust",
            "label": "Report Trust Intelligence (Mid-2)",
            "state": "completed_with_findings"
            if adapted["findings"]
            else "completed_no_findings",
            "detail": (
                f"Adapted from Mid-2 artefacts for {cid} {trust_period}"
                + (" (SYS FY2025 curated gold)." if cid == "SYS" and trust_period == "FY2025"
                   else " under data/companies/.")
            ),
            "finding_count": len(adapted["findings"]),
            "reporting_period": trust_period,
        }
    elif trust_lane:
        module_statuses["mid2_trust"] = {
            "module_id": "mid2_trust",
            "label": "Report Trust Intelligence (Mid-2)",
            "state": "integrated_not_run",
            "detail": (
                f"Mid-2 Trust lane enabled for {cid} but required artefacts are missing"
                + (f" for period {trust_period}." if trust_period else ".")
            ),
            "finding_count": 0,
            "missing": mid2_missing_for(cid, trust_period) if trust_period else mid2_missing(),
        }
    else:
        module_statuses["mid2_trust"] = {
            "module_id": "mid2_trust",
            "label": "Report Trust Intelligence (Mid-2)",
            "state": "not_integrated",
            "detail": "Mid-2 Trust lane is not enabled for this company in the platform registry.",
            "finding_count": 0,
        }

    # Cause Identification.
    if causes_artefacts_available():
        if company.lanes.get("cause_identification"):
            adapted_c = adapt_cause_identification(company_id=cid)
            findings.extend(adapted_c["findings"])
            provenance["adapters"].append(adapted_c["provenance"])
            summaries["cause_identification"] = adapted_c.get("summaries") or {}
            analysis_run_ids.append(adapted_c["analysis_run_id"])
            module_statuses["cause_identification"] = {
                "module_id": "cause_identification",
                "label": "Temporal Anomaly Intelligence (Cause Identification)",
                "state": "completed_with_findings"
                if adapted_c["findings"]
                else "completed_no_findings",
                "detail": "Adapted from Cause Identification frozen Phase 1–6 presentation outputs.",
                "finding_count": len(adapted_c["findings"]),
                "analysis_run_id": adapted_c["analysis_run_id"],
            }
        else:
            module_statuses["cause_identification"] = causes_module_status_for_company(cid)
    else:
        module_statuses["cause_identification"] = {
            "module_id": "cause_identification",
            "label": "Temporal Anomaly Intelligence (Cause Identification)",
            "state": "integrated_not_run",
            "detail": "Causes adapter present but frozen artefacts missing.",
            "finding_count": 0,
            "missing": causes_missing(),
        }

    # CCAI peer anomalies (Milestone 3).
    if ccai_artefacts_available():
        if company.lanes.get("ccai"):
            adapted_p = adapt_ccai_peer(company_id=cid)
            findings.extend(adapted_p["findings"])
            provenance["adapters"].append(adapted_p["provenance"])
            summaries["ccai"] = adapted_p.get("summaries") or {}
            analysis_run_ids.append(adapted_p["analysis_run_id"])
            module_statuses["ccai"] = {
                "module_id": "ccai",
                "label": "Cross-Company Intelligence (CCAI)",
                "state": "completed_with_findings"
                if adapted_p["findings"]
                else "completed_no_findings",
                "detail": (
                    "Adapted from frozen CCAI Phase 14 peer_anomaly_results.csv "
                    "(is_anomaly=yes only; precomputed)."
                ),
                "finding_count": len(adapted_p["findings"]),
                "analysis_run_id": adapted_p["analysis_run_id"],
            }
        else:
            module_statuses["ccai"] = ccai_module_status_for_company(cid)
    else:
        module_statuses["ccai"] = {
            "module_id": "ccai",
            "label": "Cross-Company Intelligence (CCAI)",
            "state": "integrated_not_run",
            "detail": "CCAI adapter present but Phase 14 artefacts missing.",
            "finding_count": 0,
            "missing": ccai_missing(),
        }

    if not findings and cid == "SYS" and not mid2_artefacts_available():
        raise FileNotFoundError("Mid-2 SYS Trust artefacts are not available on disk.")
    if (
        not findings
        and company.lanes.get("cause_identification")
        and not causes_artefacts_available()
        and not (company.lanes.get("ccai") and ccai_artefacts_available())
    ):
        raise FileNotFoundError(
            "Cause Identification artefacts are not available on disk: "
            + ", ".join(causes_missing())
        )
    if (
        not findings
        and cid != "SYS"
        and not company.lanes.get("cause_identification")
        and not company.lanes.get("ccai")
    ):
        raise FileNotFoundError(f"No integrated analysis available for {cid}.")

    run_id = "+".join(analysis_run_ids) if analysis_run_ids else None
    return assemble_dossier(
        company_id=cid,
        findings=findings,
        provenance=provenance,
        summaries=summaries,
        analysis_run_id=run_id,
        report_excerpt=report_excerpt,
        module_statuses=module_statuses,
    )


def _coverage_class(*, trust_ok: bool, causes_ok: bool, ccai_ok: bool) -> str:
    """Honest dossier coverage label from integrated lane availability."""
    if trust_ok and not causes_ok and not ccai_ok:
        return "trust_only"
    if trust_ok and causes_ok and ccai_ok:
        return "complete"
    if trust_ok or causes_ok or ccai_ok:
        return "partial"
    return "unsupported"


def dossier_catalog() -> dict[str, Any]:
    companies = []
    for c in list_companies():
        trust_period = default_trust_period(c.company_id) if (
            bool(c.lanes.get("mid2_trust")) or c.company_id == "SYS"
        ) else None
        trust_ok = bool(
            trust_period and mid2_artefacts_available_for(c.company_id, trust_period)
        )
        causes_ok = bool(c.lanes.get("cause_identification")) and causes_artefacts_available()
        ccai_ok = bool(c.lanes.get("ccai")) and ccai_artefacts_available()
        companies.append(
            {
                "company_id": c.company_id,
                "display_name": c.display_name,
                "dossier_supported": trust_ok or causes_ok or ccai_ok or c.company_id == "SYS",
                "coverage_class": _coverage_class(
                    trust_ok=trust_ok, causes_ok=causes_ok, ccai_ok=ccai_ok
                ),
                "lanes": c.lanes,
                "mid2_trust_available": trust_ok,
                "mid2_trust_period": trust_period if trust_ok else None,
                "cause_identification_available": causes_ok,
                "ccai_available": ccai_ok,
            }
        )
    return {
        "companies": companies,
        "default_company_id": "SYS",
        "milestone": 4,
        "causes_artefacts_available": causes_artefacts_available(),
        "mid2_artefacts_available": mid2_artefacts_available(),
        "ccai_artefacts_available": ccai_artefacts_available(),
    }


def company_supported(company_id: str) -> bool:
    company = get_company(company_id)
    if company is None:
        return False
    trust_period = default_trust_period(company.company_id) if (
        bool(company.lanes.get("mid2_trust")) or company.company_id == "SYS"
    ) else None
    trust_ok = bool(
        trust_period and mid2_artefacts_available_for(company.company_id, trust_period)
    )
    causes_ok = bool(company.lanes.get("cause_identification")) and causes_artefacts_available()
    ccai_ok = bool(company.lanes.get("ccai")) and ccai_artefacts_available()
    return trust_ok or causes_ok or ccai_ok
