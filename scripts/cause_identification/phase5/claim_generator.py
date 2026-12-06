"""Deterministic claim templates with evidence references (no LLM)."""

from __future__ import annotations

from typing import Any


def _fmt_pkr(v: Any) -> str:
    if v is None:
        return "n/a"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    sign = "-" if x < 0 else ""
    return f"{sign}PKR {abs(x):,.0f}"


def _fmt_pct(v: Any, *, valid: bool) -> str:
    if not valid or v is None:
        return "percentage change withheld (invalid / negative-prior safeguard)"
    try:
        return f"{float(v):+.2f}%"
    except (TypeError, ValueError):
        return "percentage change withheld (invalid / negative-prior safeguard)"


def _dir_word(change: Any) -> str:
    try:
        x = float(change)
    except (TypeError, ValueError):
        return "changed"
    if x > 0:
        return "increased"
    if x < 0:
        return "decreased"
    return "was unchanged"


def _pct_valid(change: dict[str, Any] | None, anomaly: dict[str, Any]) -> bool:
    if change is None:
        calc = (anomaly.get("phase1_source") or {}).get("calculation_status")
    else:
        calc = change.get("calculation_status")
    if calc in {"OK_NEGATIVE_PRIOR", "INVALID_PERCENTAGE", "NEGATIVE_PRIOR"}:
        return False
    prev = anomaly.get("previous_value")
    if change is not None and change.get("previous_value") is not None:
        prev = change.get("previous_value")
    try:
        if prev is not None and float(prev) == 0:
            return False
    except (TypeError, ValueError):
        return False
    return anomaly.get("percentage_change") is not None or (
        change is not None and change.get("percentage_change") is not None
    )


def generate_claims(
    *,
    explanation_id: str,
    anomaly: dict[str, Any],
    anomaly_id: str,
    change: dict[str, Any] | None,
    change_id: str | None,
    phase3: dict[str, Any] | None,
    phase3_id: str | None,
    contributions: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    relationship_ids: list[str],
    classification: str,
    conflicts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    ticker = anomaly["ticker"]
    fy = anomaly["financial_year"]
    metric = anomaly["metric"]
    a_class = anomaly["classification"]

    prev = anomaly.get("previous_value")
    curr = anomaly.get("current_value")
    abs_ch = anomaly.get("absolute_change")
    pct = anomaly.get("percentage_change")
    if change is not None:
        prev = change.get("previous_value", prev)
        curr = change.get("current_value", curr)
        abs_ch = change.get("absolute_change", abs_ch)
        pct = change.get("percentage_change", pct)
    pct_text = _fmt_pct(pct, valid=_pct_valid(change, anomaly))

    claims.append(
        {
            "claim_id": f"{explanation_id}::C01",
            "explanation_id": explanation_id,
            "claim_text": (
                f"During FY{fy}, {ticker} {metric} {_dir_word(abs_ch)} from "
                f"{_fmt_pkr(prev)} to {_fmt_pkr(curr)} "
                f"(absolute change {_fmt_pkr(abs_ch)}; {pct_text}). "
                f"Phase 2 classified this movement as {a_class}."
            ),
            "claim_classification": "OBSERVED_ANOMALY",
            "supporting_evidence_ids": ",".join(
                x for x in [anomaly_id, change_id] if x
            ),
            "evidence_type": "phase2_anomaly+phase1_change",
            "evidence_strength": "observed",
            "contradictory_evidence_ids": "",
            "limitation_description": (
                "Describes detected movement only; does not assert cause."
            ),
        }
    )

    p3_class = (phase3 or {}).get("contribution_classification")
    if phase3 and p3_class == "DIRECT_MATHEMATICAL":
        claims.append(
            {
                "claim_id": f"{explanation_id}::C02",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"A complete accounting identity reconciles the {metric} movement "
                    f"via direct mathematical contributions (Phase 3 {p3_class})."
                ),
                "claim_classification": "MATHEMATICAL_CONTRIBUTION",
                "supporting_evidence_ids": phase3_id or "",
                "evidence_type": "phase3_contribution",
                "evidence_strength": "mathematical",
                "contradictory_evidence_ids": "",
                "limitation_description": (
                    "Identity completeness is limited to registered components; "
                    "does not prove external business cause."
                ),
            }
        )
    elif phase3 and p3_class == "PARTIAL_MATHEMATICAL":
        claims.append(
            {
                "claim_id": f"{explanation_id}::C02",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"Only a partial accounting bridge is available for {metric} "
                    f"(Phase 3 {p3_class}). This must not be read as a complete identity."
                ),
                "claim_classification": "PARTIAL_CONTRIBUTION",
                "supporting_evidence_ids": phase3_id or "",
                "evidence_type": "phase3_contribution",
                "evidence_strength": "partial_mathematical",
                "contradictory_evidence_ids": "",
                "limitation_description": (
                    "Partial contributions are incomplete by design; residual unexplained."
                ),
            }
        )
    elif phase3 and p3_class == "ASSOCIATIVE_ONLY":
        reasons = "; ".join((phase3.get("reasons") or [])[:2])
        claims.append(
            {
                "claim_id": f"{explanation_id}::C02",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"Phase 3 found no mathematical identity for {metric}; "
                    f"classification is ASSOCIATIVE_ONLY"
                    + (f" ({reasons})" if reasons else ".")
                ),
                "claim_classification": "ASSOCIATIVE_CONTEXT",
                "supporting_evidence_ids": phase3_id or "",
                "evidence_type": "phase3_contribution",
                "evidence_strength": "associative",
                "contradictory_evidence_ids": "",
                "limitation_description": "Associative findings are not causal attribution.",
            }
        )
    elif phase3 and p3_class == "NOT_SUPPORTED":
        claims.append(
            {
                "claim_id": f"{explanation_id}::C02",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"Phase 3 contribution analysis does not support a mathematical "
                    f"explanation for the {metric} movement (NOT_SUPPORTED)."
                ),
                "claim_classification": "NOT_SUPPORTED",
                "supporting_evidence_ids": phase3_id or "",
                "evidence_type": "phase3_contribution",
                "evidence_strength": "none",
                "contradictory_evidence_ids": "",
                "limitation_description": (
                    "Absence of support is not proof of fraud or distress."
                ),
            }
        )
    elif phase3 and p3_class == "INSUFFICIENT_DATA":
        claims.append(
            {
                "claim_id": f"{explanation_id}::C02",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"Phase 3 could not evaluate contributions for {metric} "
                    f"(INSUFFICIENT_DATA). Missing observations are not treated as zero."
                ),
                "claim_classification": "INSUFFICIENT_DATA",
                "supporting_evidence_ids": phase3_id or "",
                "evidence_type": "phase3_contribution",
                "evidence_strength": "none",
                "contradictory_evidence_ids": "",
                "limitation_description": "Missing observations are not treated as zero.",
            }
        )
    else:
        claims.append(
            {
                "claim_id": f"{explanation_id}::C02",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"No Phase 3 contribution record was linked for {metric} in FY{fy}."
                ),
                "claim_classification": "MISSING_EVIDENCE",
                "supporting_evidence_ids": "",
                "evidence_type": "none",
                "evidence_strength": "none",
                "contradictory_evidence_ids": "",
                "limitation_description": (
                    "Missing contribution evidence leaves the cause unresolved."
                ),
            }
        )

    for i, c in enumerate(contributions[:8], start=1):
        cid = c.get("contribution_id") or ""
        cmetric = c.get("component_metric")
        signed = c.get("signed_contribution")
        recon = c.get("reconciliation_status") or "n/a"
        claims.append(
            {
                "claim_id": f"{explanation_id}::C03-{i:02d}",
                "explanation_id": explanation_id,
                "claim_text": (
                    f"Component {cmetric} contributed {_fmt_pkr(signed)} toward the "
                    f"{metric} change under identity "
                    f"{c.get('accounting_identity_id') or 'n/a'} "
                    f"(reconciliation: {recon})."
                ),
                "claim_classification": "COMPONENT_CONTRIBUTION",
                "supporting_evidence_ids": ",".join(
                    x for x in [cid, phase3_id] if x
                ),
                "evidence_type": "phase3_component",
                "evidence_strength": "mathematical"
                if p3_class == "DIRECT_MATHEMATICAL"
                else "partial_mathematical",
                "contradictory_evidence_ids": "",
                "limitation_description": (
                    "Signed contribution is identity-local; not an external causal proof."
                    + (
                        " Partial bridge — not a complete accounting reconciliation."
                        if p3_class == "PARTIAL_MATHEMATICAL"
                        else ""
                    )
                ),
            }
        )

    for i, (r, rid) in enumerate(zip(relationships, relationship_ids), start=1):
        if i > 10:
            break
        rclass = r.get("classification")
        rname = r.get("relationship_name") or r.get("relationship_id") or "relationship"
        counterpart = r.get("related_metric")
        if r.get("target_metric") != metric:
            counterpart = r.get("target_metric")
        if rclass in {
            "STRONG_ASSOCIATION",
            "MODERATE_ASSOCIATION",
            "TEMPORAL_ASSOCIATION",
            "POSSIBLE_EXPLANATION",
        }:
            text = (
                f"Cross-statement evaluation '{rname}' involving {counterpart} was "
                f"classified {rclass}. This provides contextual association only and "
                f"does not prove causation."
            )
            cclass = "CROSS_STATEMENT_ASSOCIATION"
            strength = (
                "association"
                if rclass in {"STRONG_ASSOCIATION", "MODERATE_ASSOCIATION"}
                else "limited"
            )
        elif rclass == "DIRECT_MATHEMATICAL":
            text = (
                f"Cross-statement relationship '{rname}' was classified "
                f"DIRECT_MATHEMATICAL with {counterpart}."
            )
            cclass = "CROSS_STATEMENT_MATH"
            strength = "mathematical"
        elif rclass == "UNSUPPORTED":
            text = (
                f"Cross-statement relationship '{rname}' with {counterpart} is "
                f"UNSUPPORTED for this company-year."
            )
            cclass = "CROSS_STATEMENT_UNSUPPORTED"
            strength = "none"
        elif rclass == "INSUFFICIENT_HISTORY":
            text = (
                f"Cross-statement relationship '{rname}' with {counterpart} has "
                f"INSUFFICIENT_HISTORY."
            )
            cclass = "CROSS_STATEMENT_INSUFFICIENT"
            strength = "none"
        else:
            text = (
                f"Cross-statement relationship '{rname}' with {counterpart} "
                f"classified {rclass}."
            )
            cclass = "CROSS_STATEMENT_OTHER"
            strength = "limited"

        claims.append(
            {
                "claim_id": f"{explanation_id}::C04-{i:02d}",
                "explanation_id": explanation_id,
                "claim_text": text,
                "claim_classification": cclass,
                "supporting_evidence_ids": rid,
                "evidence_type": "phase4_relationship",
                "evidence_strength": strength,
                "contradictory_evidence_ids": "",
                "limitation_description": (
                    "Historical/temporal association is not current-year causal proof; "
                    "no payment, collection, fraud, or liquidity-distress claim is asserted."
                ),
            }
        )

    for i, conf in enumerate(conflicts, start=1):
        claims.append(
            {
                "claim_id": f"{explanation_id}::C05-{i:02d}",
                "explanation_id": explanation_id,
                "claim_text": conf.get("description", "Conflicting evidence detected."),
                "claim_classification": "CONFLICT",
                "supporting_evidence_ids": conf.get("evidence_ids", ""),
                "evidence_type": "contradiction",
                "evidence_strength": "conflicted",
                "contradictory_evidence_ids": conf.get("contradictory_evidence_ids", ""),
                "limitation_description": (
                    "Conflict is retained explicitly; evidence was not discarded."
                ),
            }
        )

    claims.append(
        {
            "claim_id": f"{explanation_id}::C06",
            "explanation_id": explanation_id,
            "claim_text": (
                f"Assembled explanation classification is {classification}. "
                f"The engine does not invent confidence percentages or causal certainty."
            ),
            "claim_classification": "META_CLASSIFICATION",
            "supporting_evidence_ids": explanation_id,
            "evidence_type": "phase5_classifier",
            "evidence_strength": "procedural",
            "contradictory_evidence_ids": "",
            "limitation_description": (
                "Classification reflects evidence availability, not business truth."
            ),
        }
    )
    return claims


def narrative_from_claims(
    *,
    classification: str,
    evidence_strength: str,
    claims: list[dict[str, Any]],
    limitations: list[str],
    unresolved: list[str],
) -> str:
    """Deterministic paragraph from structured claims — not free-form LLM text."""
    parts = [c["claim_text"] for c in claims if c["claim_id"].endswith("::C01")]
    parts += [c["claim_text"] for c in claims if "::C02" in c["claim_id"]]
    assoc = [
        c["claim_text"]
        for c in claims
        if c["claim_classification"] == "CROSS_STATEMENT_ASSOCIATION"
    ][:2]
    parts.extend(assoc)
    parts.append(
        f"Evidence strength is described as '{evidence_strength}' with classification "
        f"{classification}."
    )
    if limitations:
        parts.append("Limitations: " + " ".join(limitations[:3]))
    if unresolved:
        parts.append("Unresolved: " + " ".join(unresolved[:3]))
    parts.append(
        "Association and partial bridges are not presented as proven causation; "
        "unsupported payment, collection, fraud, or liquidity-distress claims are not made."
    )
    return " ".join(parts)
