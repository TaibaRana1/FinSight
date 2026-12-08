"""Financial Intelligence Dossier assembler (Milestone 4 unified dossier)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from platform_kernel.dossier.interpretation import build_financial_interpretation
from platform_kernel.dossier.presentation import build_consolidated_presentation
from platform_kernel.dossier.signal_compaction import compact_signals
from platform_kernel.dossier.synthesis import (
    build_executive_summary,
    select_attention_findings,
    synthesize_relationships,
)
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
    limitations_extra: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble a dossier from FindingEnvelope dicts.

    Unavailable modules must be marked not_integrated / integrated_not_run —
    never filled with fabricated findings.
    """
    company = require_company(company_id)
    validated = [validate_finding(f).to_dict() for f in findings]
    stamp = _now_iso()
    dossier_id = f"dossier::{company.company_id}::{stamp}::{uuid4().hex[:8]}"

    trust_types = {
        "financial_trust_summary",
        "claim_verification",
        "financial_metric",
        "temporal_consistency",
        "restatement_difference",
    }
    trust_findings = [
        f
        for f in validated
        if f.get("source_module") == "mid2_trust" or f.get("finding_type") in trust_types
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

    causes_findings = [
        f for f in validated if f.get("source_module") == "cause_identification"
    ]
    temporal_anomalies = [
        f for f in causes_findings if f.get("finding_type") == "temporal_anomaly"
    ]
    cause_id_findings = [
        f for f in causes_findings if f.get("finding_type") == "cause_identification"
    ]
    ccai_findings = [
        f
        for f in validated
        if f.get("source_module") == "ccai" or f.get("finding_type") == "peer_anomaly"
    ]
    peer_anomalies = [
        f for f in ccai_findings if f.get("finding_type") == "peer_anomaly"
    ]

    statuses = {
        "mid2_trust": _module_status_block(
            module_id="mid2_trust",
            label="Report Trust Intelligence (Mid-2 SYS)",
            state="completed_with_findings"
            if trust_findings
            else (
                "completed_no_findings"
                if company.lanes.get("mid2_trust")
                else "not_integrated"
            ),
            detail=(
                "Adapted from Mid-2 gold artefacts."
                if trust_findings
                else (
                    "No Mid-2 Trust findings for this company."
                    if company.lanes.get("mid2_trust")
                    else "Mid-2 Trust not integrated for this company."
                )
            ),
            finding_count=len(trust_findings),
        ),
        "cause_identification": _module_status_block(
            module_id="cause_identification",
            label="Temporal Anomaly Intelligence (Cause Identification)",
            state=(
                "completed_with_findings"
                if causes_findings
                else (
                    "completed_no_findings"
                    if company.lanes.get("cause_identification")
                    else "not_integrated"
                )
            ),
            detail=(
                "Adapted from Cause Identification frozen artefacts."
                if causes_findings
                else (
                    "Cause Identification lane enabled but completed analysis returned no findings."
                    if company.lanes.get("cause_identification")
                    else (
                        "Causes analysis is not available for this company because it is "
                        "outside the current Tier A research coverage."
                    )
                )
            ),
            finding_count=len(causes_findings),
        ),
        "ccai": _module_status_block(
            module_id="ccai",
            label="Cross-Company Intelligence (CCAI)",
            state=(
                "completed_with_findings"
                if peer_anomalies
                else (
                    "completed_no_findings"
                    if company.lanes.get("ccai")
                    else "not_integrated"
                )
            ),
            detail=(
                "Adapted from frozen CCAI Phase 14 peer anomalies (precomputed)."
                if peer_anomalies
                else (
                    "CCAI peer lane enabled but no Phase 14 anomalies for this company."
                    if company.lanes.get("ccai")
                    else (
                        "CCAI peer analysis is not available for this company in the "
                        "Milestone 3 platform integration."
                    )
                )
            ),
            finding_count=len(peer_anomalies),
        ),
        "enterprise_fraud": _module_status_block(
            module_id="enterprise_fraud",
            label="Fraud & Transaction Investigation (Enterprise)",
            state="not_integrated",
            detail=(
                "Not integrated into the financial-statement dossier. "
                "Remains a separate Enterprise investigation module."
            ),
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

    trust_available = bool(trust_findings) or bool(
        (summaries or {}).get("independent") or (summaries or {}).get("generation")
    )

    synthesis = synthesize_relationships(validated, company_id=company.company_id)
    relationships = synthesis.get("relationships") or []
    executive = build_executive_summary(
        company=company.to_dict(),
        module_execution=statuses,
        findings=validated,
        relationships=relationships,
        summaries=summaries,
    )
    attention = select_attention_findings(validated, relationships)
    interpretation = build_financial_interpretation(
        company_id=company.company_id,
        findings=validated,
        module_execution=statuses,
        summaries=summaries or {},
    )
    compaction = compact_signals(
        validated,
        company_id=company.company_id,
        scenarios=synthesis.get("scenarios") or [],
    )
    presentation = build_consolidated_presentation(
        company=company.to_dict(),
        findings=validated,
        module_execution=statuses,
        interpretation=interpretation,
        scenarios=synthesis.get("scenarios") or [],
        compaction=compaction,
        relationships=relationships,
    )
    # Additive enrichment of executive_summary from presentation narrative.
    executive = {
        **executive,
        "finding_counts": presentation["executive_intelligence"]["finding_counts"],
        "scenario_counts_by_classification": presentation["executive_intelligence"][
            "scenario_counts_by_classification"
        ],
        "important_evidence_limitations": presentation["executive_intelligence"][
            "important_evidence_limitations"
        ],
        "narrative_bullets": presentation["executive_intelligence"]["narrative_bullets"],
        "consolidated_presentation_schema": presentation.get("schema"),
    }
    legacy_keys = _select_key_findings(
        trust_summaries,
        verification_findings,
        restatements,
        temporal_anomalies,
        cause_id_findings,
        peer_anomalies,
    )

    contributing_modules = [
        mid
        for mid, block in statuses.items()
        if block.get("state") in {"completed_with_findings", "completed_no_findings"}
    ]

    sections = {
        "executive_summary": {
            "available": True,
            "content": executive,
        },
        "company_and_reporting_context": {
            "available": True,
            "content": {
                "company": company.to_dict(),
                "reporting_periods": [p.to_dict() for p in company.periods],
                "currency": (summaries or {}).get("currency") or company.default_currency,
                "basis": (summaries or {}).get("basis") or company.default_basis,
                "source_documents": {
                    "mid2_report_excerpt_present": bool(report_excerpt),
                    "adapters": (provenance or {}).get("adapters") or [],
                },
                "module_execution": statuses,
                "modules_contributing": contributing_modules,
                "analysis_mode": {
                    "trust": "runtime_adapted_from_mid2_gold" if trust_findings else None,
                    "causes": "precomputed_frozen" if causes_findings else None,
                    "ccai": "precomputed_frozen" if peer_anomalies else None,
                },
            },
        },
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
            "available": trust_available,
            "content": {
                "summaries": trust_summaries,
                "independent": (summaries or {}).get("independent"),
                "generation": (summaries or {}).get("generation"),
                "headline_fy2025": (summaries or {}).get("headline_fy2025"),
                "note": (
                    "Claim support rates are not fraud risk scores and are not "
                    "interchangeable with Mid-1 or legacy POC trust measures."
                    if trust_available
                    else "Mid-2 Trust analysis is not available for this company."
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
                    "Mid-2 claim temporal_check failures only. "
                    "Distinct from Cause Identification temporal anomalies."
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
                "concept": "claim_temporal_consistency",
            },
        },
        "temporal_anomaly_findings": {
            "available": bool(temporal_anomalies),
            "content": {
                "findings": temporal_anomalies,
                "note": (
                    "Own-history Phase 2 ANOMALOUS/WATCH patterns from Cause Identification. "
                    "Not Mid-2 claim consistency checks. Not confirmed causes."
                    if temporal_anomalies
                    else "No temporal anomaly findings for this company."
                ),
                "module_state": statuses["cause_identification"]["state"],
                "concept": "detected_historical_anomaly",
            },
        },
        "cause_identification_findings": {
            "available": bool(cause_id_findings),
            "content": {
                "findings": cause_id_findings,
                "note": (
                    "Phase 5 suggested explanations with Phase 3/4 factors and Phase 6 potential impacts. "
                    "Association ≠ causation; not confirmed causes."
                    if cause_id_findings
                    else "No cause-identification findings for this company."
                ),
                "module_state": statuses["cause_identification"]["state"],
                "concept": "suggested_explanation_not_confirmed_cause",
            },
        },
        "cross_company_findings": {
            "available": bool(peer_anomalies),
            "content": {
                "findings": peer_anomalies,
                "summary": {
                    "peer_anomaly_count": len(peer_anomalies),
                    "evidence_unavailable_count": sum(
                        1
                        for f in peer_anomalies
                        if not (f.get("extras") or {}).get("evidence_available")
                    ),
                    "small_peer_group_count": sum(
                        1
                        for f in peer_anomalies
                        if (f.get("extras") or {}).get("small_peer_group")
                    ),
                    "precomputed": True,
                },
                "module_state": statuses["ccai"]["state"],
                "concept": "peer_relative_statistical_unusualness",
                "note": (
                    "Canonical CCAI Phase 14 peer anomalies only (is_anomaly=yes). "
                    "Distinct from Trust temporal consistency and Causes own-history anomalies. "
                    "Not fraud. Peer D/E is not Mid-2 TotalLiabilities/Equity."
                    if peer_anomalies
                    else "No CCAI peer anomaly findings for this company."
                ),
            },
        },
        "combined_findings_and_relationships": {
            "available": True,
            "content": {
                "relationship_count": synthesis.get("relationship_count") or 0,
                "relationships": relationships,
                "scenario_count": synthesis.get("scenario_count") or 0,
                "scenarios": synthesis.get("scenarios") or [],
                "scenario_methodology": synthesis.get("scenario_methodology") or {},
                "methodology": synthesis.get("methodology") or {},
                "note": (
                    "Deterministic synthesis over FindingEnvelope objects. "
                    "Related-family links are not exact metric equivalence. "
                    "Overlaps are complementary perspectives — not causation or fraud confirmation. "
                    "Scenarios classify directional company-vs-peer candidates without claiming causation."
                ),
            },
        },
        "key_findings": {
            "available": True,
            "content": {"items": legacy_keys},
        },
        "key_findings_requiring_attention": {
            "available": bool(attention),
            "content": {
                "items": attention,
                "ranking_method": (
                    "Priority bands by finding class and cross-module overlap only. "
                    "No unified numerical risk score."
                ),
            },
        },
        "financial_interpretation": {
            "available": True,
            "content": interpretation,
        },
        "compact_signals": {
            "available": True,
            "content": compaction,
        },
        "consolidated_presentation": {
            "available": True,
            "content": presentation,
        },
        "evidence_and_limitations": {
            "available": True,
            "content": presentation["evidence_and_limitations"],
        },
        "methodology_and_evidence": {
            "available": True,
            "content": {
                "provenance": provenance or {},
                "restatement_differences": restatements,
                "report_excerpt": report_excerpt,
                "evidence_index": _evidence_index(validated),
                "summaries": summaries or {},
                "precomputed_modules": [
                    mid
                    for mid in ("cause_identification", "ccai")
                    if statuses.get(mid, {}).get("state")
                    in {"completed_with_findings", "completed_no_findings"}
                ],
                "runtime_adapted_modules": [
                    mid
                    for mid in ("mid2_trust",)
                    if statuses.get(mid, {}).get("state")
                    in {"completed_with_findings", "completed_no_findings"}
                ],
                "synthesis_engine": "platform_kernel.dossier.synthesis",
                "llm_used": False,
            },
        },
        "limitations": {
            "available": True,
            "content": {
                "items": _limitations(
                    has_trust=bool(trust_findings),
                    has_causes=bool(causes_findings),
                    has_ccai=bool(peer_anomalies) or bool(company.lanes.get("ccai")),
                    company_id=company.company_id,
                    lanes=company.lanes,
                    extra=limitations_extra,
                )
            },
        },
    }

    available_sections = [name for name, block in sections.items() if block.get("available")]

    dossier = {
        "dossier_id": dossier_id,
        "schema_version": 4,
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
        "synthesis": {
            "relationship_count": synthesis.get("relationship_count") or 0,
            "scenario_count": synthesis.get("scenario_count") or 0,
            "compact_group_count": compaction.get("compact_group_count") or 0,
            "methodology": synthesis.get("methodology") or {},
        },
    }
    validate_dossier(dossier)
    return dossier


def _limitations(
    *,
    has_trust: bool,
    has_causes: bool,
    has_ccai: bool,
    company_id: str,
    lanes: dict[str, Any] | None = None,
    extra: list[str] | None = None,
) -> list[str]:
    items = [
        "Statistical anomalies are not proof of fraud or misconduct.",
        "Unusual financial movements are not proof of misconduct.",
        "Possible / suggested causes are not causal proof.",
        "Missing evidence reduces interpretability and is disclosed, not fabricated.",
        "Peer comparisons depend on peer-group size and reporting-basis comparability.",
        "Temporal consistency (Trust), temporal anomalies (Causes), and peer anomalies (CCAI) are distinct methods.",
        "CCAI peer findings are precomputed/frozen investigative signals — not live peer recomputation.",
        "CCAI peer debt-to-equity is not equivalent to Mid-2 TotalLiabilities/Equity.",
        "No universal risk score is computed; module scores are never combined.",
        "Enterprise Fraud remains not_integrated in this dossier pipeline.",
        "Absence of findings is not evidence of cleanliness in unintegrated domains.",
        "Findings require appropriate human analyst review.",
    ]
    if has_trust:
        items.append(
            "Independent claim support is preferred over generation closed-loop support when both exist."
        )
    if has_causes:
        items.append(
            "Causes findings preserve frozen Phase 1–6 outputs; anomaly scores are copied, not recomputed."
        )
    if has_ccai:
        items.append(
            "Only Phase 14 is_anomaly=yes rows become canonical peer findings; Phase 17 overlays are excluded."
        )
    lane_map = lanes or {}
    trust_only = (
        bool(lane_map.get("mid2_trust"))
        and not bool(lane_map.get("cause_identification"))
        and not bool(lane_map.get("ccai"))
    )
    if trust_only and not has_causes:
        items.append(
            f"Causes analysis is not available for {company_id} because it is outside the current Tier A research coverage."
        )
    if trust_only and not has_ccai:
        items.append(
            f"CCAI peer analysis is not available for {company_id} (no Phase 14 peer participation in this integration)."
        )
    if extra:
        items.extend(extra)
    return items


def _select_key_findings(
    trust_summaries: list[dict[str, Any]],
    verification_findings: list[dict[str, Any]],
    restatements: list[dict[str, Any]],
    temporal_anomalies: list[dict[str, Any]],
    cause_id_findings: list[dict[str, Any]],
    peer_anomalies: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    keys: list[dict[str, Any]] = []
    for f in trust_summaries:
        if f.get("score_regime") == "claim_support_mid2_independent":
            keys.append(f)
    for f in verification_findings:
        if f.get("status") in {
            "contradicted",
            "unverifiable",
            "inconclusive",
            "not_checked",
            "unavailable",
        }:
            keys.append(f)
    if not keys and trust_summaries:
        keys.append(trust_summaries[0])
    keys.extend(restatements[:5])
    anomalous = [
        f
        for f in temporal_anomalies
        if (f.get("extras") or {}).get("anomaly_classification") == "ANOMALOUS"
    ]
    watch = [
        f
        for f in temporal_anomalies
        if (f.get("extras") or {}).get("anomaly_classification") == "WATCH"
    ]
    keys.extend(anomalous[:5])
    keys.extend(watch[:3])
    keys.extend(cause_id_findings[:3])
    peers = peer_anomalies or []
    # Prefer FY2024/FY2025 peer anomalies in key list.
    priority = [
        f
        for f in peers
        if str(f.get("reporting_period") or "") in {"FY2024", "FY2025"}
    ]
    keys.extend((priority or peers)[:5])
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

    cc = dossier["sections"].get("cross_company_findings") or {}
    if (cc.get("content") or {}).get("module_state") == "not_integrated":
        if cc.get("content", {}).get("findings"):
            raise KernelValidationError(
                "cross_company_findings marked not_integrated but contains findings"
            )

    # Honesty: Causes/CCAI sections must not invent findings when not completed_*.
    causes_state = (dossier.get("module_execution") or {}).get("cause_identification", {}).get(
        "state"
    )
    if causes_state in {"not_integrated", "integrated_not_run"}:
        for section_name in ("temporal_anomaly_findings", "cause_identification_findings"):
            block = dossier["sections"].get(section_name) or {}
            if (block.get("content") or {}).get("findings"):
                raise KernelValidationError(
                    f"{section_name} has findings but cause_identification state is {causes_state}"
                )

    ccai_state = (dossier.get("module_execution") or {}).get("ccai", {}).get("state")
    if ccai_state in {"not_integrated", "integrated_not_run"}:
        block = dossier["sections"].get("cross_company_findings") or {}
        if (block.get("content") or {}).get("findings"):
            raise KernelValidationError(
                f"cross_company_findings has findings but ccai state is {ccai_state}"
            )
