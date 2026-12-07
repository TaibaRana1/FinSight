"""Flask routes for Intelligence Kernel dossier (Milestone 4)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from platform_kernel.adapters.cause_identification import (
    causes_artefacts_available,
    missing_artefacts as causes_missing,
)
from platform_kernel.adapters.ccai_peer import (
    ccai_artefacts_available,
    missing_artefacts as ccai_missing,
)
from platform_kernel.adapters.mid2_sys_trust import missing_artefacts, mid2_artefacts_available
from platform_kernel.dossier.reports import REPORT_IDS, build_report, list_available_reports
from platform_kernel.dossier.service import (
    build_company_dossier,
    company_supported,
    dossier_catalog,
)
from platform_kernel.identity import get_company, list_companies
from platform_kernel.metrics_dictionary import list_metrics
from platform_kernel.reporting_nav import (
    actual_dossier_periods,
    build_context,
    validate_registry_period,
)
from platform_kernel.validation import KernelValidationError


def register_routes(bp: Blueprint) -> None:
    @bp.get("/health")
    def health():
        return jsonify(
            {
                "ok": True,
                "feature": "FinSight Intelligence Dossier",
                "milestone": 4,
                "mid2_sys_available": mid2_artefacts_available(),
                "missing_mid2_artefacts": missing_artefacts(),
                "causes_available": causes_artefacts_available(),
                "missing_causes_artefacts": causes_missing(),
                "ccai_available": ccai_artefacts_available(),
                "missing_ccai_artefacts": ccai_missing(),
                "synthesis": True,
                "reports": sorted(REPORT_IDS),
            }
        )

    @bp.get("/metrics")
    def metrics():
        return jsonify({"metrics": list_metrics()})

    @bp.get("/companies")
    def companies():
        return jsonify(
            {
                "companies": [c.to_dict() for c in list_companies()],
                "catalog": dossier_catalog(),
            }
        )

    def _load_dossier_or_error(company_id: str):
        company = get_company(company_id)
        if company is None:
            return None, (
                jsonify(
                    {
                        "ok": False,
                        "error": "unknown_company",
                        "message": f"Company '{company_id}' is not in the platform registry.",
                    }
                ),
                404,
            )
        if not company_supported(company.company_id):
            return None, (
                jsonify(
                    {
                        "ok": False,
                        "error": "analysis_unavailable",
                        "message": (
                            f"No integrated analysis artefacts available for '{company.company_id}'."
                        ),
                        "module_execution": {
                            "mid2_trust": {
                                "state": "integrated_not_run"
                                if company.company_id == "SYS"
                                else "not_integrated",
                            },
                            "cause_identification": {
                                "state": "integrated_not_run"
                                if company.lanes.get("cause_identification")
                                else "not_integrated",
                                "detail": (
                                    "Causes adapter present but frozen artefacts unavailable."
                                    if company.lanes.get("cause_identification")
                                    else (
                                        "Causes analysis is not available for this company "
                                        "because it is outside the current Tier A research coverage."
                                    )
                                ),
                            },
                            "ccai": {
                                "state": "integrated_not_run"
                                if company.lanes.get("ccai")
                                else "not_integrated",
                            },
                            "enterprise_fraud": {"state": "not_integrated"},
                        },
                        "missing_mid2": missing_artefacts() if company.company_id == "SYS" else [],
                        "missing_causes": causes_missing()
                        if company.lanes.get("cause_identification")
                        else [],
                        "missing_ccai": ccai_missing() if company.lanes.get("ccai") else [],
                    }
                ),
                503,
            )
        try:
            payload = build_company_dossier(company.company_id)
        except KernelValidationError as exc:
            return None, (
                jsonify({"ok": False, "error": "validation_error", "message": str(exc)}),
                500,
            )
        except FileNotFoundError as exc:
            return None, (
                jsonify({"ok": False, "error": "analysis_unavailable", "message": str(exc)}),
                503,
            )
        except Exception as exc:  # noqa: BLE001
            return None, (
                jsonify({"ok": False, "error": "dossier_failed", "message": str(exc)}),
                500,
            )
        return payload, None

    @bp.get("/<company_id>/reports")
    def dossier_reports(company_id: str):
        reserved = {"health", "metrics", "companies"}
        if company_id.lower() in reserved:
            return jsonify({"ok": False, "error": "not_found"}), 404
        payload, err = _load_dossier_or_error(company_id)
        if err is not None:
            return err
        return jsonify(
            {
                "ok": True,
                "company_id": payload["company"]["company_id"],
                "reports": list_available_reports(payload),
            }
        )

    @bp.get("/<company_id>/reports/<report_id>")
    def dossier_report(company_id: str, report_id: str):
        reserved = {"health", "metrics", "companies"}
        if company_id.lower() in reserved:
            return jsonify({"ok": False, "error": "not_found"}), 404
        payload, err = _load_dossier_or_error(company_id)
        if err is not None:
            return err
        try:
            report = build_report(payload, report_id)
        except KeyError:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "unknown_report",
                        "message": f"Unknown report_id '{report_id}'.",
                        "valid": sorted(REPORT_IDS),
                    }
                ),
                404,
            )
        return jsonify(report)

    @bp.get("/<company_id>")
    def dossier(company_id: str):
        reserved = {"health", "metrics", "companies"}
        if company_id.lower() in reserved:
            return jsonify({"ok": False, "error": "not_found"}), 404
        payload, err = _load_dossier_or_error(company_id)
        if err is not None:
            return err
        canonical_id = payload["company"]["company_id"]
        period_arg = request.args.get("period")
        period_check = validate_registry_period(canonical_id, period_arg)
        if period_arg and period_check.get("supplied") and not period_check.get("ok"):
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "unsupported_period",
                        "message": period_check["message"],
                        "company_id": canonical_id,
                        "supported_periods": actual_dossier_periods(canonical_id),
                    }
                ),
                422,
            )
        selected_period = period_check.get("period")
        return jsonify(
            {
                "ok": True,
                "dossier": payload,
                "reports": list_available_reports(payload),
                "selected_period": selected_period or "ALL",
                "supported_periods": actual_dossier_periods(canonical_id),
                "navigation": build_context(canonical_id, selected_period),
            }
        )
