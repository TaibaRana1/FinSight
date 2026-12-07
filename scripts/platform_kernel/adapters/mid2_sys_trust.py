"""Mid-2 SYS Trust adapter → FindingEnvelope.

Reads existing Mid-2 gold artefacts (same files as mid2_web). Does not
recalculate ratios or re-run verification.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from platform_kernel.finding_envelope import EvidenceReference, FindingEnvelope
from platform_kernel.identity import CompanyIdentity, require_company
from platform_kernel.metrics_dictionary import resolve_mid2_metric
from platform_kernel.validation import validate_finding

REPO_ROOT = Path(__file__).resolve().parents[3]
MID2_DATA = REPO_ROOT / "FinSight Final iteration" / "data"

METRICS_JSON = MID2_DATA / "metrics" / "SYS_metrics.json"
CLAIMS_JSON = MID2_DATA / "claims" / "SYS_FY2025_claims.json"
CLEAN_JSON = MID2_DATA / "clean" / "SYS_cleaned.json"
VERIFY_JSON = MID2_DATA / "verification" / "SYS_FY2025_verification.json"
INDEPENDENT_VERIFY_JSON = MID2_DATA / "verification" / "SYS_FY2025_independent_verification.json"
REFERENCE_JSON = MID2_DATA / "reference" / "SYS_independent_reference.json"
REPORT_TXT = MID2_DATA / "reports" / "generated" / "SYS_FY2025_report.txt"

# Field mapping (Mid-2 → FindingEnvelope) is documented in FINSIGHT_INTELLIGENCE_KERNEL.md


def mid2_artefacts_available() -> bool:
    required = (METRICS_JSON, CLAIMS_JSON, CLEAN_JSON, VERIFY_JSON)
    return all(p.is_file() for p in required)


def missing_artefacts() -> list[str]:
    required = {
        "metrics": METRICS_JSON,
        "claims": CLAIMS_JSON,
        "cleaned": CLEAN_JSON,
        "verification": VERIFY_JSON,
    }
    return [name for name, path in required.items() if not path.is_file()]


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return path.name


def _status_from_mid2(status: str | None) -> str:
    mapping = {
        "Supported": "supported",
        "Contradicted": "contradicted",
        "Unverifiable": "unverifiable",
    }
    if not status:
        return "informational"
    return mapping.get(status, "informational")


def _summary_trust(verification: dict[str, Any] | None) -> dict[str, Any]:
    if not verification:
        return {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unverifiable": 0,
            "temporal_flags": 0,
            "claim_support_rate": None,
        }
    summary = verification.get("summary") or {}
    results = verification.get("results") or []
    total = int(summary.get("total_claims") or len(results) or 0)
    supported = int(summary.get("supported") or 0)
    rate = round(100.0 * supported / total, 1) if total else None
    return {
        "total_claims": total,
        "supported": supported,
        "contradicted": int(summary.get("contradicted") or 0),
        "unverifiable": int(summary.get("unverifiable") or 0),
        "temporal_flags": int(summary.get("temporal_flags") or 0),
        "claim_support_rate": rate,
    }


def load_mid2_sys_bundle() -> dict[str, Any]:
    """Load Mid-2 gold JSON without mutating files."""
    if not mid2_artefacts_available():
        raise FileNotFoundError(
            "Mid-2 SYS artefacts missing: " + ", ".join(missing_artefacts())
        )
    metrics = _load_json(METRICS_JSON)
    cleaned = _load_json(CLEAN_JSON)
    claims_doc = _load_json(CLAIMS_JSON)
    generation = _load_json(VERIFY_JSON)
    independent = (
        _load_json(INDEPENDENT_VERIFY_JSON) if INDEPENDENT_VERIFY_JSON.is_file() else None
    )
    reference = _load_json(REFERENCE_JSON) if REFERENCE_JSON.is_file() else None
    report_text = REPORT_TXT.read_text(encoding="utf-8") if REPORT_TXT.is_file() else ""
    return {
        "metrics": metrics,
        "cleaned": cleaned,
        "claims_doc": claims_doc,
        "generation": generation,
        "independent": independent,
        "reference": reference,
        "report_text": report_text,
        "paths": {
            "metrics": _rel(METRICS_JSON),
            "cleaned": _rel(CLEAN_JSON),
            "claims": _rel(CLAIMS_JSON),
            "verification": _rel(VERIFY_JSON),
            "independent_verification": _rel(INDEPENDENT_VERIFY_JSON)
            if INDEPENDENT_VERIFY_JSON.is_file()
            else None,
            "reference": _rel(REFERENCE_JSON) if REFERENCE_JSON.is_file() else None,
            "report": _rel(REPORT_TXT) if REPORT_TXT.is_file() else None,
        },
    }


def adapt_mid2_sys_trust(
    *,
    company_id: str = "SYS",
    analysis_run_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Convert Mid-2 SYS Trust gold outputs into validated FindingEnvelopes.

    Mapping summary:
    - independent verification summary → financial_trust_summary
      (score_regime=claim_support_mid2_independent)
    - generation verification summary → financial_trust_summary
      (score_regime=claim_support_mid2_generation) when present
    - each independent verification result → claim_verification
    - headline / metrics_by_period → financial_metric
    - failed temporal_check rows → temporal_consistency
    - reference cross_source_differences → restatement_difference
    """
    company = require_company(company_id)
    if company.company_id != "SYS":
        raise ValueError("Milestone 1 Mid-2 adapter supports company_id=SYS only")

    bundle = load_mid2_sys_bundle()
    metrics = bundle["metrics"]
    independent = bundle["independent"]
    generation = bundle["generation"]
    reference = bundle["reference"]
    stamp = created_at or _now_iso()
    run_id = analysis_run_id or f"mid2-sys-trust::{stamp}"

    findings: list[FindingEnvelope] = []
    ind_summary = _summary_trust(independent)
    gen_summary = _summary_trust(generation)

    # --- Trust summaries (distinct regimes) ---
    if independent is not None and ind_summary["claim_support_rate"] is not None:
        findings.append(
            validate_finding(
                FindingEnvelope(
                    finding_id=f"{run_id}::trust::independent",
                    finding_type="financial_trust_summary",
                    source_module="mid2_trust",
                    company_id=company.company_id,
                    company_name=company.display_name,
                    reporting_period="FY2025",
                    title="Independent claim support rate",
                    description=(
                        f"Independent Mid-2 verification: {ind_summary['supported']}/"
                        f"{ind_summary['total_claims']} claims Supported "
                        f"({ind_summary['claim_support_rate']}%). "
                        "This is claim support, not fraud risk."
                    ),
                    status="informational",
                    observed_value=ind_summary["claim_support_rate"],
                    unit="percent",
                    methodology=(
                        "claim_support_rate = supported / total_claims × 100 "
                        "from SYS_FY2025_independent_verification.json"
                    ),
                    limitations=[
                        "Not interchangeable with Enterprise fraud risk.",
                        "Not the legacy POC weighted trust score.",
                        "Some claims may use limited_independence verification_mode.",
                    ],
                    evidence_references=[
                        EvidenceReference(
                            evidence_id="SYS_FY2025_independent_verification",
                            kind="verification_summary",
                            source=bundle["paths"]["independent_verification"],
                        )
                    ],
                    created_at=stamp,
                    analysis_run_id=run_id,
                    score_regime="claim_support_mid2_independent",
                    extras={"summary": ind_summary},
                )
            )
        )

    if gen_summary["claim_support_rate"] is not None:
        findings.append(
            validate_finding(
                FindingEnvelope(
                    finding_id=f"{run_id}::trust::generation",
                    finding_type="financial_trust_summary",
                    source_module="mid2_trust",
                    company_id=company.company_id,
                    company_name=company.display_name,
                    reporting_period="FY2025",
                    title="Generation closed-loop claim support rate",
                    description=(
                        f"Generation closed-loop verification: {gen_summary['supported']}/"
                        f"{gen_summary['total_claims']} claims Supported "
                        f"({gen_summary['claim_support_rate']}%). "
                        "Shown separately from independent verification."
                    ),
                    status="informational",
                    observed_value=gen_summary["claim_support_rate"],
                    unit="percent",
                    methodology=(
                        "claim_support_rate = supported / total_claims × 100 "
                        "from SYS_FY2025_verification.json"
                    ),
                    limitations=[
                        "Closed-loop agreement is not fully independent audit.",
                    ],
                    evidence_references=[
                        EvidenceReference(
                            evidence_id="SYS_FY2025_verification",
                            kind="verification_summary",
                            source=bundle["paths"]["verification"],
                        )
                    ],
                    created_at=stamp,
                    analysis_run_id=run_id,
                    score_regime="claim_support_mid2_generation",
                    extras={"summary": gen_summary},
                )
            )
        )

    # Prefer independent results for claim-level findings when available.
    primary_results = (independent or generation).get("results") or []
    for row in primary_results:
        claim_id = row.get("claim_id") or "UNKNOWN"
        metric_key = row.get("metric_key") or row.get("metric")
        metric_def = resolve_mid2_metric(metric_key if isinstance(metric_key, str) else None)
        temporal = row.get("temporal_check") or {}
        evidence_ids = row.get("evidence_ids") or []
        refs = [
            EvidenceReference(
                evidence_id=str(eid),
                kind="claim_evidence",
                source=row.get("source"),
                pdf_page=row.get("pdf_page") if isinstance(row.get("pdf_page"), int) else None,
                period=row.get("period"),
                value_basis=row.get("value_basis"),
            )
            for eid in evidence_ids
            if eid
        ]
        limitations = []
        if row.get("verification_mode") == "limited_independence":
            limitations.append(
                "verification_mode=limited_independence — reference evidence is not fully separate "
                "from the generation filing family for this claim."
            )
        if temporal and temporal.get("passed") is False:
            limitations.append("Temporal consistency check did not pass for this claim.")

        findings.append(
            validate_finding(
                FindingEnvelope(
                    finding_id=f"{run_id}::claim::{claim_id}",
                    finding_type="claim_verification",
                    source_module="mid2_trust",
                    company_id=company.company_id,
                    company_name=company.display_name,
                    reporting_period=row.get("period"),
                    metric_id=metric_def.metric_id if metric_def else None,
                    title=f"Claim {claim_id}: {row.get('metric') or metric_key}",
                    description=str(row.get("reason") or "Mid-2 claim verification result."),
                    status=_status_from_mid2(row.get("status")),
                    observed_value=row.get("claimed_value")
                    if isinstance(row.get("claimed_value"), (int, float))
                    else None,
                    reference_value=row.get("verified_value")
                    if isinstance(row.get("verified_value"), (int, float))
                    else None,
                    unit=row.get("unit"),
                    evidence_references=refs,
                    methodology=(
                        f"Mid-2 verification_mode={row.get('verification_mode') or 'unknown'}; "
                        "values copied from gold verification JSON (not recomputed)."
                    ),
                    limitations=limitations,
                    created_at=stamp,
                    analysis_run_id=run_id,
                    score_regime="none",
                    extras={
                        "claim_id": claim_id,
                        "metric_key": metric_key,
                        "value_basis": row.get("value_basis"),
                        "verification_mode": row.get("verification_mode"),
                        "temporal_check": temporal or None,
                        "mid2_status": row.get("status"),
                    },
                )
            )
        )

        # Explicit temporal finding only when the check failed (avoid fabricating anomalies).
        if temporal and temporal.get("passed") is False:
            findings.append(
                validate_finding(
                    FindingEnvelope(
                        finding_id=f"{run_id}::temporal::{claim_id}",
                        finding_type="temporal_consistency",
                        source_module="mid2_trust",
                        company_id=company.company_id,
                        company_name=company.display_name,
                        reporting_period=row.get("period"),
                        metric_id=metric_def.metric_id if metric_def else None,
                        title=f"Temporal inconsistency on claim {claim_id}",
                        description=(
                            "Mid-2 temporal_check failed: "
                            + "; ".join(temporal.get("issues") or ["see verification record"])
                        ),
                        status="watch",
                        evidence_references=refs,
                        methodology="Copied from Mid-2 verification temporal_check (not recomputed).",
                        limitations=[
                            "This is claim temporal consistency within Trust analysis, "
                            "not Cause Identification temporal anomaly detection."
                        ],
                        created_at=stamp,
                        analysis_run_id=run_id,
                        extras={"temporal_check": temporal, "claim_id": claim_id},
                    )
                )
            )

    # --- Financial metrics (from Mid-2 metrics JSON; no recalculation) ---
    for period, block in (metrics.get("metrics_by_period") or {}).items():
        for metric_name, payload in (block or {}).items():
            if not isinstance(payload, dict):
                continue
            if payload.get("available") is False:
                continue
            value = payload.get("rounded")
            if value is None:
                value = payload.get("value")
            if value is None:
                # Missing numeric result — skip; do not coerce to 0.
                continue
            if not isinstance(value, (int, float)):
                continue
            metric_def = resolve_mid2_metric(metric_name)
            input_ids = [i for i in (payload.get("inputs") or []) if i]
            findings.append(
                validate_finding(
                    FindingEnvelope(
                        finding_id=f"{run_id}::metric::{period}::{metric_name}",
                        finding_type="financial_metric",
                        source_module="mid2_trust",
                        company_id=company.company_id,
                        company_name=company.display_name,
                        reporting_period=period,
                        metric_id=metric_def.metric_id if metric_def else None,
                        title=f"{metric_name} ({period})",
                        description=(
                            f"Mid-2 computed metric {metric_name} for {period}. "
                            f"Formula: {payload.get('formula') or 'see Mid-2 metrics JSON'}."
                        ),
                        status="informational",
                        observed_value=float(value),
                        unit=payload.get("unit"),
                        evidence_references=[
                            EvidenceReference(
                                evidence_id=str(eid),
                                kind="metric_input",
                                period=period,
                                value_basis=payload.get("value_basis"),
                            )
                            for eid in input_ids
                        ]
                        or [
                            EvidenceReference(
                                evidence_id=f"{company.company_id}-{period}-{metric_name}",
                                kind="computed_metric",
                                source=bundle["paths"]["metrics"],
                                period=period,
                                value_basis=payload.get("value_basis"),
                            )
                        ],
                        methodology=(
                            "Value copied from SYS_metrics.json (python_formula). "
                            "Kernel does not recompute."
                        ),
                        limitations=[
                            "DebtToEquity uses TotalLiabilities/TotalEquity (audited Mid-2 definition)."
                            if metric_name == "DebtToEquity"
                            else "Metric definition follows Mid-2 SYS Trust dictionary."
                        ],
                        created_at=stamp,
                        analysis_run_id=run_id,
                        extras={
                            "mid2_metric_key": metric_name,
                            "formula": payload.get("formula"),
                            "value_basis": payload.get("value_basis"),
                            "source_document": payload.get("source_document"),
                        },
                    )
                )
            )

    # --- Restatement differences (actual reference artefact only) ---
    if reference:
        for diff in reference.get("cross_source_differences_vs_generation") or []:
            if not isinstance(diff, dict):
                continue
            metric_name = diff.get("metric")
            period = diff.get("period") or "FY2024"
            metric_def = resolve_mid2_metric(metric_name if isinstance(metric_name, str) else None)
            findings.append(
                validate_finding(
                    FindingEnvelope(
                        finding_id=(
                            f"{run_id}::restatement::{period}::{metric_name or 'metric'}"
                        ),
                        finding_type="restatement_difference",
                        source_module="mid2_trust",
                        company_id=company.company_id,
                        company_name=company.display_name,
                        reporting_period=period,
                        metric_id=metric_def.metric_id if metric_def else None,
                        title=f"Restatement difference: {metric_name} ({period})",
                        description=(
                            f"Original vs restated/working difference recorded in independent "
                            f"reference store (status={diff.get('status')})."
                        ),
                        status="informational",
                        observed_value=diff.get("generation_value")
                        if isinstance(diff.get("generation_value"), (int, float))
                        else None,
                        reference_value=diff.get("reference_value")
                        if isinstance(diff.get("reference_value"), (int, float))
                        else None,
                        methodology="Copied from SYS_independent_reference.json cross_source_differences.",
                        limitations=[
                            "Does not assert fraud; documents restatement provenance only."
                        ],
                        evidence_references=[
                            EvidenceReference(
                                evidence_id="SYS_independent_reference",
                                kind="reference_difference",
                                source=bundle["paths"]["reference"],
                                period=period,
                            )
                        ],
                        created_at=stamp,
                        analysis_run_id=run_id,
                        extras={"delta": diff.get("delta"), "independence": diff.get("independence")},
                    )
                )
            )

    return {
        "company": company.to_dict(),
        "analysis_run_id": run_id,
        "created_at": stamp,
        "source_module": "mid2_trust",
        "provenance": {
            "adapter": "platform_kernel.adapters.mid2_sys_trust.adapt_mid2_sys_trust",
            "artefacts": bundle["paths"],
            "independent_verification_available": independent is not None,
            "note": "Findings are adapted from Mid-2 gold outputs; ratios and verifications are not recomputed.",
        },
        "summaries": {
            "independent": ind_summary,
            "generation": gen_summary,
            "headline_fy2025": metrics.get("headline_fy2025") or {},
            "currency": metrics.get("currency") or cleaned_currency(bundle),
            "basis": metrics.get("basis") or "consolidated",
            "comparison": metrics.get("comparison") or "FY2025 vs FY2024",
        },
        "findings": [f.to_dict() for f in findings],
        "report_excerpt": (bundle["report_text"] or "")[:2000],
    }


def cleaned_currency(bundle: dict[str, Any]) -> str:
    cleaned = bundle.get("cleaned") or {}
    metrics = bundle.get("metrics") or {}
    return metrics.get("currency") or cleaned.get("currency") or "PKR"


def company_identity_for_sys() -> CompanyIdentity:
    return require_company("SYS")
