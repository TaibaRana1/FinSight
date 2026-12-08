"""Individual analytical reports and consolidated dossier views (Milestone 4).

Reports are projections of the assembled dossier — they do not rerun research.
"""

from __future__ import annotations

from typing import Any


REPORT_IDS = frozenset(
    {
        "trust",
        "temporal",
        "cross_company",
        "fraud",
        "consolidated",
    }
)


def list_available_reports(dossier: dict[str, Any]) -> list[dict[str, Any]]:
    modules = dossier.get("module_execution") or {}
    sections = dossier.get("sections") or {}

    def _state(mid: str) -> str:
        return (modules.get(mid) or {}).get("state") or "not_integrated"

    return [
        {
            "report_id": "trust",
            "title": "Financial Trust Report",
            "module_id": "mid2_trust",
            "state": _state("mid2_trust"),
            "available": _state("mid2_trust")
            in {"completed_with_findings", "completed_no_findings"},
            "independent_ui": "/mid2",
        },
        {
            "report_id": "temporal",
            "title": "Temporal Analysis Report",
            "module_id": "cause_identification",
            "state": _state("cause_identification"),
            "available": _state("cause_identification")
            in {"completed_with_findings", "completed_no_findings"},
            "independent_ui": "/causes",
        },
        {
            "report_id": "cross_company",
            "title": "Cross-Company Analysis Report",
            "module_id": "ccai",
            "state": _state("ccai"),
            "available": _state("ccai")
            in {"completed_with_findings", "completed_no_findings"},
            "independent_ui": "/ccai",
            "precomputed": True,
        },
        {
            "report_id": "fraud",
            "title": "Fraud Investigation Report",
            "module_id": "enterprise_fraud",
            "state": _state("enterprise_fraud"),
            "available": False,
            "independent_ui": None,
            "note": (
                "Fraud & Transaction Intelligence remains a separate Enterprise module "
                "and is not mixed into financial-statement anomaly scores."
            ),
        },
        {
            "report_id": "consolidated",
            "title": "Financial Intelligence Dossier",
            "module_id": "platform_kernel",
            "state": "completed_with_findings"
            if dossier.get("findings")
            else "completed_no_findings",
            "available": True,
            "independent_ui": "/dossier",
            "includes_synthesis": bool(
                ((sections.get("combined_findings_and_relationships") or {}).get("content") or {})
                .get("relationships")
            ),
        },
    ]


def build_report(dossier: dict[str, Any], report_id: str) -> dict[str, Any]:
    rid = (report_id or "").strip().lower()
    if rid not in REPORT_IDS:
        raise KeyError(f"Unknown report_id: {report_id}")

    company = dossier.get("company") or {}
    modules = dossier.get("module_execution") or {}
    sections = dossier.get("sections") or {}
    available = list_available_reports(dossier)

    base = {
        "ok": True,
        "report_id": rid,
        "company_id": company.get("company_id"),
        "company": company,
        "generated_at": dossier.get("generated_at"),
        "dossier_id": dossier.get("dossier_id"),
        "schema_version": dossier.get("schema_version"),
        "available_reports": available,
        "module_execution": modules,
    }

    if rid == "trust":
        state = (modules.get("mid2_trust") or {}).get("state")
        return {
            **base,
            "title": "Financial Trust Report",
            "available": state in {"completed_with_findings", "completed_no_findings"},
            "state": state,
            "precomputed": False,
            "runtime_adapted": True,
            "sections": {
                "financial_trust_assessment": sections.get("financial_trust_assessment"),
                "verification_findings": sections.get("verification_findings"),
                "available_financial_metrics": sections.get("available_financial_metrics"),
                "temporal_consistency": sections.get("temporal_consistency"),
            },
            "findings": [
                f
                for f in dossier.get("findings") or []
                if f.get("source_module") == "mid2_trust"
            ],
            "note": (
                "Adapted from Mid-2 gold artefacts. Claim support is not a fraud score."
                if state != "not_integrated"
                else "Mid-2 Trust is not integrated for this company."
            ),
        }

    if rid == "temporal":
        state = (modules.get("cause_identification") or {}).get("state")
        return {
            **base,
            "title": "Temporal Analysis Report",
            "available": state in {"completed_with_findings", "completed_no_findings"},
            "state": state,
            "precomputed": True,
            "sections": {
                "temporal_anomaly_findings": sections.get("temporal_anomaly_findings"),
                "cause_identification_findings": sections.get(
                    "cause_identification_findings"
                ),
            },
            "findings": [
                f
                for f in dossier.get("findings") or []
                if f.get("source_module") == "cause_identification"
            ],
            "note": (
                "Frozen Causes research (own-history). Suggested explanations are not confirmed causes."
                if state != "not_integrated"
                else "Causes analysis is not available for this company."
            ),
        }

    if rid == "cross_company":
        state = (modules.get("ccai") or {}).get("state")
        return {
            **base,
            "title": "Cross-Company Analysis Report",
            "available": state in {"completed_with_findings", "completed_no_findings"},
            "state": state,
            "precomputed": True,
            "sections": {
                "cross_company_findings": sections.get("cross_company_findings"),
            },
            "findings": [
                f
                for f in dossier.get("findings") or []
                if f.get("source_module") == "ccai"
                or f.get("finding_type") == "peer_anomaly"
            ],
            "note": (
                "Frozen CCAI Phase 14 peer anomalies (is_anomaly=yes). Not live recomputation. Not fraud."
                if state != "not_integrated"
                else "CCAI peer analysis is not available for this company."
            ),
        }

    if rid == "fraud":
        state = (modules.get("enterprise_fraud") or {}).get("state") or "not_integrated"
        return {
            **base,
            "title": "Fraud Investigation Report",
            "available": False,
            "state": state,
            "sections": {},
            "findings": [],
            "note": (
                "Fraud & Transaction Intelligence remains independently runnable in Enterprise "
                "and is not integrated into this financial-statement dossier pipeline."
            ),
        }

    # consolidated
    return {
        **base,
        "title": "Financial Intelligence Dossier",
        "available": True,
        "state": "completed_with_findings"
        if dossier.get("findings")
        else "completed_no_findings",
        "precomputed_sources": True,
        "sections": {
            "executive_summary": sections.get("executive_summary"),
            "company_and_reporting_context": sections.get("company_and_reporting_context"),
            "financial_data_reliability": sections.get("financial_trust_assessment"),
            "financial_interpretation": sections.get("financial_interpretation"),
            "financial_performance_and_historical_behaviour": {
                "temporal_anomaly_findings": sections.get("temporal_anomaly_findings"),
                "cause_identification_findings": sections.get(
                    "cause_identification_findings"
                ),
            },
            "cross_company_benchmarking": sections.get("cross_company_findings"),
            "combined_findings_and_relationships": sections.get(
                "combined_findings_and_relationships"
            ),
            "key_findings_requiring_attention": sections.get(
                "key_findings_requiring_attention"
            ),
            "evidence_and_methodology": sections.get("methodology_and_evidence"),
            "limitations_and_disclaimer": sections.get("limitations"),
        },
        "findings": dossier.get("findings") or [],
        "synthesis": (
            (sections.get("combined_findings_and_relationships") or {}).get("content") or {}
        ),
        "note": (
            "Consolidated view synthesises available modules without merging incompatible scores."
        ),
    }
