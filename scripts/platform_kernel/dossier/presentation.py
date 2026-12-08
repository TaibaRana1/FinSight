"""Consolidated Financial Intelligence Dossier presentation (Phase 3 Step 5).

Additive presentation only. Does NOT recompute Trust / Causes / CCAI research,
scenario classifications, interpretation assessments, or compaction groupings.
Deterministic; no LLM; no overall financial-health score.
"""

from __future__ import annotations

from collections import Counter
from typing import Any


FORBIDDEN_CAUSAL_PHRASES = (
    "caused by",
    "proves fraud",
    "is fraud",
    "will increase",
    "will decrease",
    "recommend buy",
    "recommend sell",
    "guaranteed",
)


def _norm_period(value: Any) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip().upper()
    if text.startswith("FY") or text.startswith("CY"):
        return text
    return text


def _finding_index(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for f in findings:
        fid = f.get("finding_id")
        if not fid:
            continue
        extras = f.get("extras") or {}
        rows.append(
            {
                "finding_id": fid,
                "finding_type": f.get("finding_type"),
                "source_module": f.get("source_module"),
                "reporting_period": f.get("reporting_period"),
                "metric_id": f.get("metric_id") or extras.get("panel_metric"),
                "status": f.get("status"),
                "title": f.get("title"),
                "verification_status": f.get("status")
                if f.get("finding_type") == "claim_verification"
                else None,
                "fully_verified": extras.get("fully_verified"),
                "evidence_available": extras.get("evidence_available"),
                "display_label": extras.get("display_label"),
            }
        )
    rows.sort(key=lambda r: str(r.get("finding_id") or ""))
    return rows


def _scenario_classification_counts(scenarios: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(
        str(s.get("scenario_classification") or "unclassified") for s in scenarios or []
    )
    # Stable key order for deterministic JSON.
    order = [
        "contradictory_signals",
        "company_specific_candidate",
        "peer_aligned_candidate",
        "industry_wide",
        "insufficient_evidence",
        "unclassified",
    ]
    out: dict[str, int] = {}
    for key in order:
        if counts.get(key):
            out[key] = int(counts[key])
    for key, value in sorted(counts.items()):
        if key not in out:
            out[key] = int(value)
    return out


def _coverage_from_state(state: str) -> str:
    if state in {"not_integrated", "integrated_not_run"}:
        return "not_integrated"
    if state == "completed_no_findings":
        return "completed_without_findings"
    if state == "completed_with_findings":
        return "completed_with_findings"
    return state


def _is_trust_only_module_coverage(module_execution: dict[str, Any]) -> bool:
    """True when Trust completed and Causes/CCAI are coverage gaps (not integrated)."""
    trust_state = ((module_execution or {}).get("mid2_trust") or {}).get("state") or ""
    causes_cov = _coverage_from_state(
        ((module_execution or {}).get("cause_identification") or {}).get("state")
        or "not_integrated"
    )
    ccai_cov = _coverage_from_state(
        ((module_execution or {}).get("ccai") or {}).get("state") or "not_integrated"
    )
    return trust_state.startswith("completed") and causes_cov == "not_integrated" and ccai_cov == "not_integrated"


def _module_coverage_rows(
    module_execution: dict[str, Any],
    *,
    company_id: str,
) -> list[dict[str, Any]]:
    labels = {
        "mid2_trust": "Report Trust Intelligence",
        "cause_identification": "Causes Temporal Anomaly Intelligence",
        "ccai": "Cross-Company Anomaly Intelligence",
    }
    trust_only = _is_trust_only_module_coverage(module_execution)
    rows = []
    for mid, label in labels.items():
        block = (module_execution or {}).get(mid) or {}
        state = block.get("state") or "not_integrated"
        coverage = _coverage_from_state(state)
        note = block.get("detail") or ""
        if trust_only and mid in {"cause_identification", "ccai"}:
            note = (
                (note + " " if note else "")
                + f"Trust-only coverage for {company_id}: missing module is not a negative financial result "
                "and does not imply absence of anomalies."
            ).strip()
        rows.append(
            {
                "module_id": mid,
                "label": label,
                "state": state,
                "coverage": coverage,
                "finding_count": block.get("finding_count") or 0,
                "detail": note,
                "trust_only_gap": trust_only and mid in {"cause_identification", "ccai"},
            }
        )
    return rows


def _evidence_limitations_catalog(
    findings: list[dict[str, Any]],
    *,
    module_execution: dict[str, Any],
    company_id: str,
    scenarios: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Structured limitations with finding-id traceability."""
    items: list[dict[str, Any]] = []

    def add(kind: str, text: str, finding_ids: list[str] | None = None) -> None:
        items.append(
            {
                "kind": kind,
                "text": text,
                "finding_ids": [str(x) for x in (finding_ids or []) if x],
            }
        )

    for f in findings:
        extras = f.get("extras") or {}
        fid = str(f.get("finding_id") or "")
        if f.get("finding_type") == "claim_verification" and f.get("status") in {
            "inconclusive",
            "unverifiable",
            "not_checked",
            "unavailable",
            "contradicted",
        }:
            add(
                "inconclusive_verification",
                f"Trust claim {(extras.get('claim_id') or fid)} status="
                f"{f.get('status')} ({extras.get('display_label') or f.get('status')}).",
                [fid],
            )
        if f.get("finding_type") == "peer_anomaly":
            if extras.get("evidence_available") is False:
                add(
                    "attenuated_peer_evidence",
                    f"Peer anomaly {extras.get('panel_metric') or f.get('metric_id')} "
                    f"{f.get('reporting_period')}: evidence_available=False — attenuated.",
                    [fid],
                )
            if extras.get("small_peer_group"):
                add(
                    "missing_peer_evidence",
                    f"Peer anomaly {extras.get('panel_metric') or f.get('metric_id')} "
                    f"{f.get('reporting_period')}: small peer group "
                    f"(n={extras.get('peer_group_size')}).",
                    [fid],
                )
        mid = str(f.get("metric_id") or "")
        if mid in {"cost_of_sales", "finance_cost", "administrative_expenses"} and f.get(
            "finding_type"
        ) in {"temporal_anomaly", "cause_identification", "financial_metric"}:
            add(
                "signed_expense_caveat",
                f"{mid} may use signed expense conventions; interpret direction carefully.",
                [fid],
            )

    # Definition-incompatible D/E (Trust vs CCAI) — cite both sides when present.
    trust_de = [
        str(f.get("finding_id"))
        for f in findings
        if f.get("metric_id") == "debt_to_equity_total_liabilities" and f.get("finding_id")
    ]
    peer_de = [
        str(f.get("finding_id"))
        for f in findings
        if f.get("finding_type") == "peer_anomaly"
        and (f.get("extras") or {}).get("panel_metric") == "debt_to_equity"
        and f.get("finding_id")
    ]
    if trust_de and peer_de:
        add(
            "incompatible_metric_definitions",
            "Mid-2 TotalLiabilities/Equity is not interchangeable with CCAI peer debt_to_equity.",
            trust_de[:2] + peer_de[:2],
        )

    for mid, block in (module_execution or {}).items():
        state = (block or {}).get("state")
        if state in {"not_integrated", "integrated_not_run"} and mid in {
            "cause_identification",
            "ccai",
            "enterprise_fraud",
        }:
            add(
                "missing_module_coverage",
                f"Module {mid} state={state}: {(block or {}).get('detail') or 'not available'}. "
                "Missing coverage is not a negative financial result.",
                [],
            )

    for s in scenarios or []:
        periods = s.get("periods_involved") or []
        if len(periods) >= 2:
            add(
                "multi_period_comparison",
                f"Scenario '{s.get('title')}' involves multiple periods: "
                + ", ".join(str(p) for p in periods)
                + ".",
                list(s.get("supporting_finding_ids") or [])[:4],
            )

    if _is_trust_only_module_coverage(module_execution):
        add(
            "missing_module_coverage",
            f"{company_id} is Trust-only in this integration: Causes and CCAI are not integrated. "
            "Do not infer industry-wide or peer conclusions from missing modules.",
            [],
        )

    # Deduplicate by (kind, text).
    seen: set[tuple[str, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in items:
        key = (item["kind"], item["text"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _executive_narrative(
    *,
    company: dict[str, Any],
    module_rows: list[dict[str, Any]],
    interpretation: dict[str, Any] | None,
    scenarios: list[dict[str, Any]],
    compaction: dict[str, Any] | None,
    findings: list[dict[str, Any]],
    limitation_items: list[dict[str, Any]],
) -> list[str]:
    """Deterministic prose bullets from existing structured outputs only."""
    bullets: list[str] = []
    cid = company.get("company_id")
    name = company.get("display_name") or cid
    periods = sorted(
        {
            _norm_period(f.get("reporting_period"))
            for f in findings
            if _norm_period(f.get("reporting_period"))
        }
    )
    bullets.append(
        f"{name} ({cid}): Financial Intelligence Dossier covering "
        + (", ".join(periods) if periods else "available reporting periods")
        + "."
    )

    contributing = [r for r in module_rows if r["coverage"].startswith("completed")]
    missing = [r for r in module_rows if r["coverage"] == "not_integrated"]
    if contributing:
        bullets.append(
            "Research coverage: "
            + "; ".join(
                f"{r['label']} ({r['state']}, findings={r['finding_count']})"
                for r in contributing
            )
            + "."
        )
    if missing:
        bullets.append(
            "Not integrated for this company: "
            + ", ".join(r["label"] for r in missing)
            + ". Missing modules are coverage gaps, not financial conclusions."
        )

    counts = (compaction or {}).get("counts") or {}
    if counts:
        bullets.append(
            "Finding inventory: "
            f"original={counts.get('original_finding_count')}, "
            f"unique in compact groups={counts.get('unique_findings_represented')}, "
            f"group-member slots={counts.get('group_member_count')} "
            f"(overlaps={counts.get('overlapping_finding_count')}), "
            f"uncompacted={counts.get('uncompacted_finding_count')}."
        )

    company_level = (interpretation or {}).get("company_level") or {}
    for label, key in (
        ("Improving observations", "improving"),
        ("Deteriorating observations", "deteriorating"),
        ("Mixed observations", "mixed"),
    ):
        values = company_level.get(key) or []
        if values:
            bullets.append(f"{label}: " + "; ".join(str(v) for v in values[:4]) + ".")

    cannot = company_level.get("cannot_currently_conclude") or []
    if cannot:
        bullets.append(
            "Cannot currently conclude: " + "; ".join(str(v) for v in cannot[:4]) + "."
        )

    class_counts = _scenario_classification_counts(scenarios)
    if class_counts:
        bullets.append(
            "Scenario classifications: "
            + ", ".join(f"{k}={v}" for k, v in class_counts.items())
            + "."
        )
    contradictory = [
        s for s in scenarios or [] if s.get("scenario_classification") == "contradictory_signals"
    ]
    for s in contradictory[:3]:
        bullets.append(
            f"Contradictory signals: {s.get('title')} "
            f"(reporting {s.get('reporting_period')}; periods involved "
            f"{', '.join(s.get('periods_involved') or []) or 'n/a'})."
        )

    peer_findings = [f for f in findings if f.get("finding_type") == "peer_anomaly"]
    if peer_findings:
        attenuated = sum(
            1
            for f in peer_findings
            if (f.get("extras") or {}).get("evidence_available") is False
        )
        bullets.append(
            f"Peer comparison: {len(peer_findings)} CCAI peer anomaly finding(s); "
            f"{attenuated} attenuated (evidence_available=False). "
            "Attenuated peer evidence is not fully supported."
        )
    elif any(r["module_id"] == "ccai" and r["coverage"] == "not_integrated" for r in module_rows):
        bullets.append(
            "Peer comparison: CCAI not integrated — no peer conclusions and no "
            "industry-wide inferences are available."
        )

    lim_kinds = Counter(i["kind"] for i in limitation_items)
    if lim_kinds:
        bullets.append(
            "Important evidence limitations present: "
            + ", ".join(f"{k}={v}" for k, v in sorted(lim_kinds.items()))
            + "."
        )

    bullets.append(
        "FinSight concludes only from integrated module outputs. "
        "No overall financial-health score is assigned; anomalies are not fraud proof; "
        "suggested explanations are not causal proof."
    )

    # Guard against accidental causal phrasing in generated bullets.
    cleaned = []
    for b in bullets:
        lower = b.lower()
        if any(p in lower for p in FORBIDDEN_CAUSAL_PHRASES):
            continue
        cleaned.append(b)
    return cleaned


def build_consolidated_presentation(
    *,
    company: dict[str, Any],
    findings: list[dict[str, Any]],
    module_execution: dict[str, Any],
    interpretation: dict[str, Any] | None = None,
    scenarios: list[dict[str, Any]] | None = None,
    compaction: dict[str, Any] | None = None,
    relationships: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build additive presentation payload for the consolidated dossier UI."""
    cid = str(company.get("company_id") or "").upper()
    scenarios = scenarios or []
    compaction = compaction or {}
    module_rows = _module_coverage_rows(module_execution, company_id=cid)
    limitation_items = _evidence_limitations_catalog(
        findings,
        module_execution=module_execution,
        company_id=cid,
        scenarios=scenarios,
    )
    narrative = _executive_narrative(
        company=company,
        module_rows=module_rows,
        interpretation=interpretation,
        scenarios=scenarios,
        compaction=compaction,
        findings=findings,
        limitation_items=limitation_items,
    )
    counts = compaction.get("counts") or {
        "original_finding_count": compaction.get("original_finding_count"),
        "unique_findings_represented": compaction.get("unique_findings_represented")
        or compaction.get("findings_represented_in_groups"),
        "group_member_count": compaction.get("group_member_count"),
        "overlapping_finding_count": compaction.get("overlapping_finding_count"),
        "uncompacted_finding_count": compaction.get("uncompacted_finding_count"),
        "compact_group_count": compaction.get("compact_group_count"),
    }

    return {
        "schema": "financial_intelligence_presentation_v1",
        "llm_used": False,
        "numeric_health_score": None,
        "section_index": [
            {"id": "executive", "title": "Executive Financial Intelligence Summary"},
            {"id": "coverage", "title": "Research Coverage and Module Status"},
            {"id": "trust", "title": "Report Trust Intelligence"},
            {"id": "interpretation", "title": "Historical Financial Interpretation"},
            {"id": "temporal", "title": "Temporal Anomaly Intelligence"},
            {"id": "ccai", "title": "Cross-Company Intelligence"},
            {"id": "scenarios", "title": "Scenario-Aware Synthesis"},
            {"id": "compact", "title": "Compact Signals"},
            {"id": "evidence", "title": "Evidence and Limitations"},
            {"id": "findings", "title": "Original Findings Index"},
        ],
        "executive_intelligence": {
            "company_id": cid,
            "company_name": company.get("display_name") or cid,
            "reporting_periods": sorted(
                {
                    _norm_period(f.get("reporting_period"))
                    for f in findings
                    if _norm_period(f.get("reporting_period"))
                }
            ),
            "research_coverage": module_rows,
            "finding_counts": counts,
            "scenario_counts_by_classification": _scenario_classification_counts(scenarios),
            "important_evidence_limitations": [
                {
                    "kind": i["kind"],
                    "text": i["text"],
                    "finding_ids": i["finding_ids"][:4],
                }
                for i in limitation_items
                if i["kind"]
                in {
                    "inconclusive_verification",
                    "attenuated_peer_evidence",
                    "incompatible_metric_definitions",
                    "missing_module_coverage",
                }
            ][:12],
            "narrative_bullets": narrative,
            "disclaimer": (
                "Deterministic summary from integrated module outputs only. "
                "No investment recommendation, fraud allegation, or invented causation."
            ),
        },
        "research_coverage": {
            "modules": module_rows,
            "trust_only": _is_trust_only_module_coverage(module_execution),
            "note": (
                "Module absence is a coverage fact, never a financial deterioration signal."
            ),
        },
        "evidence_and_limitations": {
            "items": limitation_items,
            "count": len(limitation_items),
        },
        "finding_index": _finding_index(findings),
        "relationship_count": len(relationships or []),
        "methodology": {
            "engine": "platform_kernel.dossier.presentation",
            "deterministic": True,
            "modifies_research_outputs": False,
            "uses_existing": [
                "findings",
                "module_execution",
                "financial_interpretation",
                "scenarios",
                "compact_signals",
            ],
        },
    }
