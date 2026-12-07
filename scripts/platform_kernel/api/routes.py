"""Flask routes for Intelligence Kernel dossier (Milestone 1)."""

from __future__ import annotations

from flask import Blueprint, jsonify

from platform_kernel.adapters.mid2_sys_trust import missing_artefacts, mid2_artefacts_available
from platform_kernel.dossier.service import build_sys_trust_dossier, dossier_catalog
from platform_kernel.identity import get_company, list_companies
from platform_kernel.metrics_dictionary import list_metrics
from platform_kernel.validation import KernelValidationError


def register_routes(bp: Blueprint) -> None:
    @bp.get("/health")
    def health():
        return jsonify(
            {
                "ok": True,
                "feature": "FinSight Intelligence Kernel",
                "milestone": 1,
                "mid2_sys_available": mid2_artefacts_available(),
                "missing_mid2_artefacts": missing_artefacts(),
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

    @bp.get("/<company_id>")
    def dossier(company_id: str):
        # Registered after /health|/metrics|/companies so those paths win.
        reserved = {"health", "metrics", "companies"}
        if company_id.lower() in reserved:
            return jsonify({"ok": False, "error": "not_found"}), 404
        company = get_company(company_id)
        if company is None:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "unknown_company",
                        "message": f"Company '{company_id}' is not in the Milestone 1 registry.",
                    }
                ),
                404,
            )
        if company.company_id != "SYS":
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "dossier_not_supported",
                        "message": (
                            f"Company '{company.company_id}' is registered but has no "
                            "integrated Trust adapter in Milestone 1."
                        ),
                        "module_execution": {
                            "mid2_trust": {
                                "state": "not_integrated",
                                "detail": "No adapter for this company yet.",
                            },
                            "cause_identification": {"state": "not_integrated"},
                            "ccai": {"state": "not_integrated"},
                            "enterprise_fraud": {"state": "not_integrated"},
                        },
                    }
                ),
                404,
            )
        if not mid2_artefacts_available():
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "analysis_unavailable",
                        "message": "Mid-2 SYS gold artefacts are missing.",
                        "missing": missing_artefacts(),
                        "module_execution": {
                            "mid2_trust": {
                                "state": "integrated_not_run",
                                "detail": "Adapter exists but gold artefacts are unavailable.",
                            }
                        },
                    }
                ),
                503,
            )
        try:
            payload = build_sys_trust_dossier()
        except KernelValidationError as exc:
            return jsonify({"ok": False, "error": "validation_error", "message": str(exc)}), 500
        except FileNotFoundError as exc:
            return jsonify({"ok": False, "error": "analysis_unavailable", "message": str(exc)}), 503
        except Exception as exc:  # noqa: BLE001
            return jsonify({"ok": False, "error": "dossier_failed", "message": str(exc)}), 500
        return jsonify({"ok": True, "dossier": payload})
