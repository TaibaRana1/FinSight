"""Orchestrate Retriever → Reasoning → Consistency → Writer."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .consistency import check_consistency
from .reasoning import reason_over_evidence
from .retriever import retrieve_evidence
from .writer_agent import write_report


def generate_with_agents(
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
    *,
    project_root: Path,
    reference_path: Path | None = None,
    sources: dict[str, Any] | None = None,
    use_llm: bool = True,
    verification_feedback: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    packet = retrieve_evidence(
        cleaned,
        metrics,
        project_root=project_root,
        sources=sources,
    )
    if verification_feedback:
        packet["verification_feedback"] = verification_feedback

    reasoning = reason_over_evidence(packet)
    consistency = check_consistency(
        packet,
        reasoning,
        reference_path=reference_path,
    )
    # If prior verification feedback exists, append limitations
    if verification_feedback:
        reasoning = dict(reasoning)
        risks = list(reasoning.get("risk_factors") or [])
        for item in verification_feedback:
            risks.append(
                {
                    "level": "verification_feedback",
                    "text": (
                        f"Prior verification {item.get('status')}: "
                        f"{item.get('claim_id')} {item.get('metric')} — {item.get('reason')}"
                    ),
                    "evidence_ids": item.get("evidence_ids") or [],
                }
            )
        reasoning["risk_factors"] = risks

    writer = write_report(packet, reasoning, consistency, use_llm=use_llm)
    return {
        "retriever": packet,
        "reasoning": reasoning,
        "consistency": consistency,
        "writer": writer,
        "generation_mode": writer["generation_mode"],
        "report_text": writer["report_text"],
        "mode_note": writer["mode_note"],
    }
