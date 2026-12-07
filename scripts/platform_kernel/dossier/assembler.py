"""Financial Intelligence Dossier assembler (Milestone 1: Trust-only population)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from platform_kernel.identity import require_company
from platform_kernel.validation import (
    KernelValidationError,
    validate_finding,
    validate_module_execution_state,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _module_status_block(
    *,
    module_id: str,
    label: str,
    state: str,
    detail: str,
    finding_count: int = 0,
) -> dict[str, Any]:
    return {
        "module_id": module_id,
        "label": label,
        "state": validate_module_execution_state(state),
        "detail": detail,
        "finding_count": finding_count,
    }


def assemble_dossier(
    *,
    company_id: str,
    findings: list[dict[str, Any]],
    provenance: dict[str, Any] | None = None,
    summaries: dict[str, Any] | None = None,
    analysis_run_id: str | None = None,
    report_excerpt: str | None = None,
    module_statuses: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble a dossier from FindingEnvelope dicts.

    Unavailable modules must be marked not_integrated / integrated_not_run —
    never filled with fabricated findings.
    """
    company = require_company(company_id)
    validated = [validate_finding(f).to_dict() for f in findings]
    stamp = _now_iso()
    dossier_id = f"dossier::{company.company_id}::{stamp}::{uuid4().hex[:8]}"

    trust_findings = [
        f
        for f in validated
        if f.get("source_module") == "mid2_trust"
        or f.get("finding_type")
        in {
            "financial_trust_summary",
            "claim_verification",
            "financial_metric",
            "temporal_consistency",
            "restatement_difference",
        }
    ]
    temporal_from_trust = [
        f for f in trust_findings if f.get("finding_type") == "temporal_consistency"
    ]
    metrics_findings = [
        f for f in trust_findings if f.get("finding_type") == "financial_metric"
    ]
    verification_findings = [
        f for f in trust_findings if f.get("finding_type") == "claim_verification"
    ]
    trust_summaries = [
        f for f in trust_findings if f.get("finding_type") == "financial_trust_summary"
    ]
    restatements = [
        f for f in trust_findings if f.get("finding_type") == "restatement_difference"
    ]

    # Default module statuses for Milestone 1.
    statuses = {
        "mid2_trust": _module_status_block(
            module_id="mid2_trust",
            label="Report Trust Intelligence (Mid-2 SYS)",
            state="completed_with_findings"
            if trust_findings
            else "completed_no_findings",
            detail="Adapted from Mid-2 gold artefacts.",
            finding_count=len(trust_findings),
        ),
        "cause_identification": _module_status_block(
            module_id="cause_identification",
            label="Temporal Anomaly Intelligence (Cause Identification)",
            state="not_integrated",
            detail="Not integrated in Milestone 1. No Causes findings are included.",
        ),
        "ccai": _module_status_block(
            module_id="ccai",
            label="Cross-Company Intelligence (CCAI)",
            state="not_integrated",
            detail="Not integrated in Milestone 1. No peer findings are included.",
        ),
        "enterprise_fraud": _module_status_block(
            module_id="enterprise_fraud",
            label="Fraud & Transaction Investigation (Enterprise)",
            state="not_integrated",
            detail="Not integrated in Milestone 1. Fraud risk is not part of this dossier.",
        ),
    }
    if module_statuses:
        for key, block in module_statuses.items():
            if key in statuses and isinstance(block, dict):
                statuses[key] = {
                    **statuses[key],
                    **block,
                    "state": validate_module_execution_state(
                        block.get("state") or statuses[key]["state"]
                    ),
                }

    sections = {
        "company_overview": {
            "available": True,
            "content": {
                "company": company.to_dict(),
                "comparison": (summaries or {}).get("comparison"),
                "currency": (summaries or {}).get("currency") or company.default_currency,
                "basis": (summaries or {}).get("basis") or company.default_basis,
            },
        },
        "financial_trust_assessment": {
            "available": bool(trust_summaries) or bool(summaries),
            "content": {
                "summaries": trust_summaries,
                "independent": (summaries or {}).get("independent"),
                "generation": (summaries or {}).get("generation"),
                "headline_fy2025": (summaries or {}).get("headline_fy2025"),
                "note": (
                    "Claim support rates are not fraud risk scores and are not "
                    "interchangeable with Mid-1 or legacy POC trust measures."
                ),
            },
        },
        "verification_findings": {
            "available": bool(verification_findings),
            "content": {"findings": verification_findings},
        },
        "available_financial_metrics": {
            "available": bool(metrics_findings),
            "content": {
                "findings": metrics_findings,
                "note": "Values copied from Mid-2 SYS_metrics.json; not recomputed by the kernel.",
            },
        },
        "temporal_consistency": {
            "available": bool(temporal_from_trust),
            "content": {
                "findings": temporal_from_trust,
                "note": (
                    "Only Mid-2 claim temporal_check failures are listed. "
                    "This is not Cause Identification anomaly detection."
                    if temporal_from_trust
                    else "No failed Mid-2 temporal checks supplied."
                ),
                "module_state": "completed_with_findings"
                if temporal_from_trust
                else (
                    "completed_no_findings"
                    if trust_findings
                    else "not_integrated"
                ),
            },
        },
        "cross_company_findings": {
            "available": False,
            "content": {
                "findings": [],
                "module_state": "not_integrated",
                "note": "CCAI is not integrated in Milestone 1. No peer findings invented.",
            },
        },
        "key_findings": {
            "available": True,
            "content": {
                "items": _select_key_findings(
                    trust_summaries, verification_findings, restatements
                )
            },
        },
        "methodology_and_evidence": {
            "available": True,
            "content": {
                "provenance": provenance or {},
                "restatement_differences": restatements,
                "report_excerpt": report_excerpt,
                "evidence_index": _evidence_index(validated),
            },
        },
        "limitations": {
            "available": True,
            "content": {
                "items": [
                    "Milestone 1 dossier includes Mid-2 SYS Trust analysis only.",
                    "Temporal Anomaly (Causes), Cross-Company (CCAI), and Enterprise Fraud modules are not integrated.",
                    "No universal risk score is computed.",
                    "Missing modules are marked not_integrated — absence of findings is not evidence of cleanliness in those domains.",
                    "Independent claim support is preferred over generation closed-loop support when both exist.",
                ]
            },
        },
    }

    available_sections = [name for name, block in sections.items() if block.get("available")]

    dossier = {
        "dossier_id": dossier_id,
        "schema_version": 1,
        "company": company.to_dict(),
        "reporting_periods": [p.to_dict() for p in company.periods],
        "generated_at": stamp,
        "analysis_run_id": analysis_run_id,
        "available_sections": available_sections,
        "module_execution": statuses,
        "sections": sections,
        "findings": validated,
        "limitations": sections["limitations"]["content"]["items"],
        "provenance": provenance or {},
    }
    validate_dossier(dossier)
    return dossier


def _select_key_findings(
    trust_summaries: list[dict[str, Any]],
    verification_findings: list[dict[str, Any]],
    restatements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    keys: list[dict[str, Any]] = []
    for f in trust_summaries:
        if f.get("score_regime") == "claim_support_mid2_independent":
            keys.append(f)
    for f in verification_findings:
        if f.get("status") in {"contradicted", "unverifiable"}:
            keys.append(f)
    # If everything supported, still surface the independent trust summary only.
    if not keys and trust_summaries:
        keys.append(trust_summaries[0])
    keys.extend(restatements[:5])
    return keys


def _evidence_index(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for f in findings:
        for ref in f.get("evidence_references") or []:
            eid = ref.get("evidence_id")
            if not eid or eid in seen:
                continue
            seen.add(eid)
            out.append(ref)
    return out


def validate_dossier(dossier: dict[str, Any]) -> None:
    required = (
        "dossier_id",
        "company",
        "generated_at",
        "available_sections",
        "module_execution",
        "sections",
        "findings",
        "limitations",
    )
    for key in required:
        if key not in dossier:
            raise KernelValidationError(f"dossier missing required field: {key}")
    if not isinstance(dossier["findings"], list):
        raise KernelValidationError("dossier.findings must be a list")
    for f in dossier["findings"]:
        validate_finding(f)
    for mod, block in (dossier.get("module_execution") or {}).items():
        if not isinstance(block, dict) or "state" not in block:
            raise KernelValidationError(f"module_execution.{mod} missing state")
        validate_module_execution_state(block["state"])

    # Honesty: non-integrated modules must not contribute fabricated section findings.
    cc = dossier["sections"].get("cross_company_findings") or {}
    if (cc.get("content") or {}).get("module_state") == "not_integrated":
        if cc.get("content", {}).get("findings"):
            raise KernelValidationError(
                "cross_company_findings marked not_integrated but contains findings"
            )
