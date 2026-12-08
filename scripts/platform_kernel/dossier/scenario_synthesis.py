"""Scenario-aware cross-module synthesis (Phase 3 Step 3).

Deterministic financial scenario reasoning over FindingEnvelope outputs.
Does not rebuild Trust / Causes / CCAI research. Does not use an LLM.
Does not claim causation from correlation.

Directional field meanings (documented before use)
-------------------------------------------------
Causes temporal_anomaly.extras:
  - change_direction: INCREASE | DECREASE — own-history movement between prior FY
    and reporting_period (Causes-authored; already accounts for signed expenses).
  - anomaly_classification: ANOMALOUS | WATCH — unusualness severity, not direction.

CCAI peer_anomaly.extras:
  - anomaly_direction: higher | lower — cross-sectional unusualness of the *company*
    versus the peer distribution (NOT a peer cohort time-series trend).
  - evidence_available: whether source observation IDs are present.
  - peer_group_size / small_peer_group: sample adequacy.

Trust financial_metric:
  - observed_value by reporting_period — YoY direction derived only when both
    FY2024 and FY2025 envelopes exist for the same metric_id.
  - No native direction field.

Trust claim_verification.extras:
  - fully_verified / pdf_outcome / agreement_status — Step 1 honesty semantics.
  - inconclusive PDF never becomes fully verified.

Peer time-series ("generally increasing/decreasing" across the industry) is
**not available** in current envelopes. Absence of a peer anomaly is never
interpreted as normal industry performance or industry-wide movement.
"""

from __future__ import annotations

from typing import Any

from platform_kernel.dossier.synthesis import (
    EXACT_COMPATIBLE,
    INCOMPATIBLE_PAIRS,
    RELATED_FAMILY,
    _is_incompatible,
    _norm_period,
    _panel,
)

FOCUS_PERIODS = frozenset({"FY2024", "FY2025"})

SCENARIO_CLASSIFICATIONS = frozenset(
    {
        "company_specific_candidate",
        "peer_aligned_candidate",
        "industry_wide_candidate",
        "contradictory_signals",
        "insufficient_evidence",
    }
)

COMPANY_DIRECTIONS = frozenset(
    {
        "increasing",
        "decreasing",
        "stable",
        "anomalous_increase",
        "anomalous_decrease",
        "unknown",
    }
)

# Honest peer labels given available data (cross-section, not cohort trend).
PEER_DIRECTIONS = frozenset(
    {
        "generally_increasing",  # reserved — requires peer cohort YoY (unavailable)
        "generally_decreasing",  # reserved — requires peer cohort YoY (unavailable)
        "mixed",
        "no_comparable_evidence",
        "insufficient_sample",
        "company_higher_vs_peers",  # cross-sectional CCAI higher
        "company_lower_vs_peers",  # cross-sectional CCAI lower
        "attenuated_peer_signal",
    }
)

EVIDENCE_QUALITY_LABELS = frozenset(
    {
        "fully_supported",
        "verification_inconclusive",
        "attenuated_peer_evidence",
        "insufficient_sample",
        "module_missing",
        "definition_incompatible",
        "company_only",
    }
)

# Metrics where raw observed/reference sign conventions are unsafe for YoY invent.
SIGNED_EXPENSE_METRICS = frozenset(
    {"cost_of_sales", "finance_cost", "administrative_expenses"}
)

# Exact-compatible scenario families: Trust metric ↔ CCAI panel.
SCENARIO_EXACT_METRICS: dict[str, str] = {
    "current_ratio": "current_ratio",
    "gross_profit_margin": "gross_profit_margin",
    "net_profit_margin": "net_profit_margin",
}

# Related-family (not equivalent) Causes line-item ↔ CCAI panel for directional compare.
SCENARIO_RELATED: dict[str, str] = {
    "gross_profit": "gross_profit_margin",
    "revenue": "net_profit_margin",  # related only — revenue vs NPM
    "long_term_borrowings": "debt_to_equity",  # related; D/E Mid-2 still incompatible
    "operating_cash_flow": "operating_cash_flow_to_net_profit",
    "profit_after_tax": "net_profit_margin",
}


def _peer_signal_usable(extras: dict[str, Any]) -> tuple[bool, str, list[str]]:
    """Return (usable_for_voting, peer_direction_label, limitations)."""
    limitations: list[str] = []
    evidence_available = extras.get("evidence_available")
    small = bool(extras.get("small_peer_group"))
    size = extras.get("peer_group_size")
    try:
        size_n = int(size) if size is not None else None
    except (TypeError, ValueError):
        size_n = None

    if evidence_available is False:
        limitations.append(
            "CCAI evidence_available=False — source observation IDs incomplete; "
            "peer signal attenuated."
        )
    if small or (size_n is not None and size_n < 3):
        limitations.append(
            f"Peer sample insufficient (small_peer_group={small}, peer_group_size={size_n})."
        )
        if evidence_available is not False:
            return False, "insufficient_sample", limitations
        return False, "attenuated_peer_signal", limitations
    if evidence_available is False:
        return False, "attenuated_peer_signal", limitations

    direction = extras.get("anomaly_direction") or extras.get("direction")
    if direction:
        d = str(direction).strip().lower()
        if d == "higher":
            return True, "company_higher_vs_peers", limitations
        if d == "lower":
            return True, "company_lower_vs_peers", limitations
    return False, "no_comparable_evidence", limitations + [
        "Peer anomaly lacks usable anomaly_direction."
    ]


def _company_direction_from_temporal(f: dict[str, Any]) -> str:
    extras = f.get("extras") or {}
    classification = str(extras.get("anomaly_classification") or "").upper()
    direction = str(extras.get("change_direction") or "").upper()
    if direction == "INCREASE":
        return "anomalous_increase" if classification == "ANOMALOUS" else "increasing"
    if direction == "DECREASE":
        return "anomalous_decrease" if classification == "ANOMALOUS" else "decreasing"
    return "unknown"


def _company_direction_from_trust_yoy(
    v_curr: float, v_prior: float, *, eps: float = 1e-9
) -> str:
    if abs(v_curr - v_prior) <= eps:
        return "stable"
    return "increasing" if v_curr > v_prior else "decreasing"


def _claim_quality(
    findings: list[dict[str, Any]], *, metric_id: str, period: str
) -> dict[str, Any]:
    matches = [
        f
        for f in findings
        if f.get("finding_type") == "claim_verification"
        and f.get("metric_id") == metric_id
        and _norm_period(f.get("reporting_period")) == period
    ]
    if not matches:
        return {
            "status": "unavailable",
            "fully_verified": False,
            "evidence_quality": "company_only",
            "limitations": [f"No Trust claim_verification for {metric_id} {period}."],
        }
    best = sorted(
        matches,
        key=lambda f: (
            0 if f.get("status") == "supported" else 1,
            0 if (f.get("extras") or {}).get("fully_verified") else 1,
            str(f.get("finding_id") or ""),
        ),
    )[0]
    extras = best.get("extras") or {}
    fully = bool(extras.get("fully_verified"))
    status = best.get("status")
    limitations: list[str] = []
    if not fully or status in {"inconclusive", "unverifiable", "not_checked"}:
        limitations.append(
            f"Trust verification for {metric_id} {period} is {status} "
            f"({extras.get('display_label')}); inconclusive PDF is never fully verified."
        )
        quality = "verification_inconclusive"
    else:
        quality = "fully_supported"
    return {
        "status": status,
        "fully_verified": fully,
        "display_label": extras.get("display_label"),
        "finding_ids": [f.get("finding_id") for f in matches if f.get("finding_id")],
        "evidence_quality": quality,
        "limitations": limitations,
    }


def _metric_index(
    findings: list[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for f in findings:
        if f.get("finding_type") != "financial_metric":
            continue
        mid = f.get("metric_id")
        period = _norm_period(f.get("reporting_period"))
        if mid and period:
            out[(str(mid), period)] = f
    return out


def _scenario_shell(
    *,
    scenario_id: str,
    classification: str,
    title: str,
    metrics: list[str],
    period: str | None,
    company_direction: str,
    peer_direction: str,
    evidence_quality: str,
) -> dict[str, Any]:
    return {
        "scenario_id": scenario_id,
        "scenario_classification": classification,
        "title": title,
        "reporting_period": period,
        "periods_involved": [],
        "metrics_involved": metrics,
        "company_direction": company_direction,
        "peer_direction": peer_direction,
        "peer_relative_position": None,
        "compatibility": None,
        "supporting_finding_ids": [],
        "verification_limitations": [],
        "interpretation": "",
        "evidence_quality": evidence_quality,
        "cannot_conclude": [],
        "competing_explanations": [],
        "causation_claimed": False,
        "industry_inferred_from_missing_anomaly": False,
    }


def _attach_periods_involved(
    scenario: dict[str, Any],
    findings_by_id: dict[str, dict[str, Any]],
) -> None:
    """Populate explicit fiscal periods from supporting findings (no label collapse)."""
    periods: list[str] = []
    for fid in scenario.get("supporting_finding_ids") or []:
        f = findings_by_id.get(str(fid) if fid else "")
        if not f:
            continue
        p = _norm_period(f.get("reporting_period"))
        if p and p not in periods:
            periods.append(p)
    periods.sort()
    scenario["periods_involved"] = periods
    # Keep reporting_period as primary focus when set; never erase multi-period truth.
    if not scenario.get("reporting_period") and len(periods) == 1:
        scenario["reporting_period"] = periods[0]


def _classify_company_vs_peer(
    *,
    company_direction: str,
    peer_usable: bool,
    peer_direction: str,
) -> tuple[str, str, list[str]]:
    """Return (classification, interpretation, cannot_conclude)."""
    cannot: list[str] = []
    if peer_direction in {
        "no_comparable_evidence",
        "attenuated_peer_signal",
        "insufficient_sample",
    }:
        cannot.append(
            "Peer cohort time-series (generally increasing/decreasing) is unavailable; "
            "absence of usable peer evidence is not industry-normal performance."
        )
        return (
            "insufficient_evidence",
            (
                f"Company direction is {company_direction}, but peer comparison is "
                f"{peer_direction}. No peer-aligned or industry-wide claim is justified."
            ),
            cannot,
        )

    if not peer_usable:
        return (
            "insufficient_evidence",
            "Peer signal present but not usable for scenario voting.",
            cannot,
        )

    # Usable cross-sectional peer unusualness → company appears distinctive vs peers.
    # This is a candidate only — not proof the movement is company-specific.
    if peer_direction in {"company_higher_vs_peers", "company_lower_vs_peers"}:
        cannot.append(
            "CCAI anomaly_direction is cross-sectional unusualness, not peer YoY trend; "
            "peer_aligned_candidate and industry_wide_candidate require cohort time-series "
            "which current envelopes do not provide."
        )
        return (
            "company_specific_candidate",
            (
                f"Company direction={company_direction} with usable peer-relative "
                f"position={peer_direction}. Candidate for company-distinctive unusualness "
                "versus the peer set — not causation, not industry-wide inference."
            ),
            cannot,
        )

    return (
        "insufficient_evidence",
        "Unable to classify company-vs-peer scenario from available fields.",
        cannot,
    )


def _build_exact_metric_scenarios(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
    metrics: dict[tuple[str, str], dict[str, Any]],
    peers_by_key: dict[tuple[str, str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for mid, panel in SCENARIO_EXACT_METRICS.items():
        if _is_incompatible(mid, panel):
            continue
        m25 = metrics.get((mid, "FY2025"))
        m24 = metrics.get((mid, "FY2024"))
        if not m25 or not isinstance(m25.get("observed_value"), (int, float)):
            continue
        if m24 and isinstance(m24.get("observed_value"), (int, float)):
            company_dir = _company_direction_from_trust_yoy(
                float(m25["observed_value"]), float(m24["observed_value"])
            )
        else:
            company_dir = "unknown"

        claim_q = _claim_quality(findings, metric_id=mid, period="FY2025")
        peer_list = peers_by_key.get(("FY2025", panel), [])
        finding_ids = [m25.get("finding_id")]
        if m24:
            finding_ids.append(m24.get("finding_id"))
        finding_ids.extend(claim_q.get("finding_ids") or [])

        if not peer_list:
            sc = _scenario_shell(
                scenario_id=f"scenario::{company_id}::exact::{mid}::FY2025",
                classification="insufficient_evidence",
                title=f"Trust {mid} YoY without usable peer panel evidence",
                metrics=[mid, panel],
                period="FY2025",
                company_direction=company_dir,
                peer_direction="no_comparable_evidence",
                evidence_quality=claim_q["evidence_quality"],
            )
            sc["compatibility"] = "exact_definition"
            sc["supporting_finding_ids"] = [x for x in finding_ids if x]
            sc["verification_limitations"] = list(claim_q.get("limitations") or [])
            sc["interpretation"] = (
                f"Mid-2 {mid} company direction={company_dir} "
                f"({m24.get('observed_value') if m24 else 'n/a'} → {m25.get('observed_value')}). "
                "No CCAI peer anomaly for this panel/period — cannot classify "
                "peer-aligned or industry-wide scenarios."
            )
            sc["cannot_conclude"] = [
                "No peer anomaly is not evidence that peers moved similarly or normally.",
            ]
            out.append(sc)
            continue

        for pf in peer_list:
            extras = pf.get("extras") or {}
            usable, peer_dir, peer_lims = _peer_signal_usable(extras)
            classification, interpretation, cannot = _classify_company_vs_peer(
                company_direction=company_dir,
                peer_usable=usable,
                peer_direction=peer_dir,
            )
            quality = claim_q["evidence_quality"]
            if not usable:
                quality = (
                    "insufficient_sample"
                    if peer_dir == "insufficient_sample"
                    else "attenuated_peer_evidence"
                )
            elif quality == "fully_supported":
                quality = "fully_supported"

            sc = _scenario_shell(
                scenario_id=(
                    f"scenario::{company_id}::exact::{mid}::FY2025::{pf.get('finding_id')}"
                ),
                classification=classification,
                title=f"Exact-compatible {mid} company vs peer relative position",
                metrics=[mid, panel],
                period="FY2025",
                company_direction=company_dir,
                peer_direction=peer_dir,
                evidence_quality=quality,
            )
            sc["compatibility"] = "exact_definition"
            sc["peer_relative_position"] = extras.get("anomaly_direction")
            sc["supporting_finding_ids"] = [
                x for x in finding_ids + [pf.get("finding_id")] if x
            ]
            sc["verification_limitations"] = list(claim_q.get("limitations") or []) + peer_lims
            sc["interpretation"] = interpretation + (
                f" Trust values FY2024→FY2025: "
                f"{m24.get('observed_value') if m24 else 'n/a'} → {m25.get('observed_value')}."
            )
            sc["cannot_conclude"] = cannot
            out.append(sc)
    return out


def _build_related_temporal_peer_scenarios(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
    peers_by_key: dict[tuple[str, str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    temporals = [
        f
        for f in findings
        if f.get("finding_type") == "temporal_anomaly"
        and _norm_period(f.get("reporting_period")) in FOCUS_PERIODS
    ]
    for tf in temporals:
        cause_metric = str(tf.get("metric_id") or "")
        period = _norm_period(tf.get("reporting_period"))
        if not cause_metric or not period:
            continue
        if cause_metric in SIGNED_EXPENSE_METRICS:
            # Direction from Causes change_direction only; still flag sign convention.
            pass
        company_dir = _company_direction_from_temporal(tf)
        related_panels = list(RELATED_FAMILY.get(cause_metric, ()))
        # Prefer mapped scenario related panel when present.
        preferred = SCENARIO_RELATED.get(cause_metric)
        if preferred and preferred not in related_panels:
            related_panels = [preferred, *related_panels]

        for panel in related_panels:
            if _is_incompatible(cause_metric, panel):
                sc = _scenario_shell(
                    scenario_id=(
                        f"scenario::{company_id}::incompat::{cause_metric}::{panel}::{period}"
                    ),
                    classification="insufficient_evidence",
                    title=f"Incompatible definitions not compared: {cause_metric} vs {panel}",
                    metrics=[cause_metric, panel],
                    period=period,
                    company_direction=company_dir,
                    peer_direction="no_comparable_evidence",
                    evidence_quality="definition_incompatible",
                )
                sc["compatibility"] = "incompatible_definitions"
                sc["supporting_finding_ids"] = [tf.get("finding_id")]
                sc["verification_limitations"] = [
                    "Definitions are incompatible — no directional join performed."
                ]
                sc["interpretation"] = (
                    "Metric definitions must not be compared as if identical."
                )
                sc["cannot_conclude"] = [
                    "No scenario classification across incompatible definitions."
                ]
                out.append(sc)
                continue

            # Special case: borrowings related to CCAI D/E is related-family only;
            # never treat as Mid-2 TotalLiabilities/Equity equivalence.
            compat = "related_family_not_equivalent"
            peer_list = peers_by_key.get((period, panel), [])
            if not peer_list:
                sc = _scenario_shell(
                    scenario_id=(
                        f"scenario::{company_id}::related::{cause_metric}::{panel}"
                        f"::{period}::{tf.get('finding_id')}"
                    ),
                    classification="insufficient_evidence",
                    title=(
                        f"Own-history {cause_metric} without comparable peer {panel} evidence"
                    ),
                    metrics=[cause_metric, panel],
                    period=period,
                    company_direction=company_dir,
                    peer_direction="no_comparable_evidence",
                    evidence_quality="company_only",
                )
                sc["compatibility"] = compat
                sc["supporting_finding_ids"] = [tf.get("finding_id")]
                if cause_metric in SIGNED_EXPENSE_METRICS:
                    sc["verification_limitations"].append(
                        f"{cause_metric} may use signed expense conventions; "
                        "direction taken only from Causes change_direction."
                    )
                sc["interpretation"] = (
                    f"Company {company_dir} in {cause_metric} ({period}). "
                    f"No peer anomaly for related panel {panel}. "
                    "Related family only — not the same metric."
                )
                sc["cannot_conclude"] = [
                    "Missing peer anomaly ≠ industry-normal or peer-aligned movement.",
                ]
                out.append(sc)
                continue

            for pf in peer_list:
                extras = pf.get("extras") or {}
                usable, peer_dir, peer_lims = _peer_signal_usable(extras)
                classification, interpretation, cannot = _classify_company_vs_peer(
                    company_direction=company_dir,
                    peer_usable=usable,
                    peer_direction=peer_dir,
                )
                quality = "fully_supported" if usable else (
                    "insufficient_sample"
                    if peer_dir == "insufficient_sample"
                    else "attenuated_peer_evidence"
                )
                sc = _scenario_shell(
                    scenario_id=(
                        f"scenario::{company_id}::related::{cause_metric}::{panel}"
                        f"::{period}::{tf.get('finding_id')}::{pf.get('finding_id')}"
                    ),
                    classification=classification,
                    title=(
                        f"Related-family {cause_metric} vs peer {panel} "
                        f"({period})"
                    ),
                    metrics=[cause_metric, panel],
                    period=period,
                    company_direction=company_dir,
                    peer_direction=peer_dir,
                    evidence_quality=quality,
                )
                sc["compatibility"] = compat
                sc["peer_relative_position"] = extras.get("anomaly_direction")
                sc["supporting_finding_ids"] = [
                    x for x in [tf.get("finding_id"), pf.get("finding_id")] if x
                ]
                sc["verification_limitations"] = list(peer_lims)
                if cause_metric in SIGNED_EXPENSE_METRICS:
                    sc["verification_limitations"].append(
                        f"{cause_metric} signed-expense convention: direction from Causes only."
                    )
                if panel == "debt_to_equity":
                    sc["verification_limitations"].append(
                        "CCAI debt_to_equity is interest-bearing-or-fallback — not Mid-2 "
                        "TotalLiabilities/Equity."
                    )
                sc["interpretation"] = (
                    interpretation
                    + f" Related-family link only ({cause_metric} ≠ {panel})."
                )
                sc["cannot_conclude"] = cannot
                out.append(sc)
    return out


def _build_indicator_combination_scenarios(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
    metrics: dict[tuple[str, str], dict[str, Any]],
) -> list[dict[str, Any]]:
    """Competing / co-occurring financial indicator patterns (not causal)."""
    out: list[dict[str, Any]] = []
    period = "FY2025"

    def _yoy(mid: str) -> tuple[str | None, list[str], list[Any]]:
        m25 = metrics.get((mid, "FY2025"))
        m24 = metrics.get((mid, "FY2024"))
        ids = []
        vals = []
        if m25 and isinstance(m25.get("observed_value"), (int, float)):
            ids.append(m25.get("finding_id"))
            vals.append(float(m25["observed_value"]))
        else:
            return None, [], []
        if m24 and isinstance(m24.get("observed_value"), (int, float)):
            ids.append(m24.get("finding_id"))
            vals.insert(0, float(m24["observed_value"]))
            return _company_direction_from_trust_yoy(vals[1], vals[0]), ids, vals
        # revenue_growth is already a YoY rate on FY2025.
        if mid == "revenue_growth":
            g = float(m25["observed_value"])
            if g > 0:
                return "increasing", ids, [g]
            if g < 0:
                return "decreasing", ids, [g]
            return "stable", ids, [g]
        return "unknown", ids, vals

    rg_dir, rg_ids, rg_vals = _yoy("revenue_growth")
    gpm_dir, gpm_ids, gpm_vals = _yoy("gross_profit_margin")
    npm_dir, npm_ids, npm_vals = _yoy("net_profit_margin")
    cr_dir, cr_ids, _ = _yoy("current_ratio")
    de_dir, de_ids, de_vals = _yoy("debt_to_equity_total_liabilities")

    # Revenue decline with margin expansion.
    if rg_dir == "decreasing" and (
        gpm_dir == "increasing" or npm_dir == "increasing"
    ):
        claim_lims: list[str] = []
        for mid in ("revenue_growth", "gross_profit_margin", "net_profit_margin"):
            claim_lims.extend(
                _claim_quality(findings, metric_id=mid, period=period).get("limitations")
                or []
            )
        sc = _scenario_shell(
            scenario_id=f"scenario::{company_id}::combo::revenue_decline_margin_expansion::{period}",
            classification="contradictory_signals",
            title="Revenue decline with margin expansion",
            metrics=["revenue_growth", "gross_profit_margin", "net_profit_margin"],
            period=period,
            company_direction="mixed_indicators",
            peer_direction="no_comparable_evidence",
            evidence_quality="company_only",
        )
        # mixed_indicators is narrative; keep company_direction field constrained —
        # store primary revenue direction and explain combination in interpretation.
        sc["company_direction"] = "decreasing"  # revenue primary
        sc["supporting_finding_ids"] = [x for x in rg_ids + gpm_ids + npm_ids if x]
        sc["verification_limitations"] = list(dict.fromkeys(claim_lims))
        sc["interpretation"] = (
            f"Revenue growth {rg_vals[0] if rg_vals else 'n/a'}% (decline) co-occurs with "
            f"margin improvement "
            f"(GPM direction={gpm_dir}, NPM direction={npm_dir}). "
            "Competing explanations possible (mix, cost, pricing); not a proven mechanism."
        )
        sc["competing_explanations"] = [
            "Cost reduction or mix shift improving margins despite lower revenue.",
            "One-off gross-profit items unrelated to sustainable margin expansion.",
            "Measurement/restatement effects — check Trust verification limitations.",
        ]
        sc["cannot_conclude"] = [
            "Cannot determine which explanation is correct from envelopes alone.",
            "Peer alignment not assessed in this indicator-combination scenario.",
        ]
        sc["compatibility"] = "trust_indicator_combination"
        out.append(sc)

    # Profitability improvement with increasing borrowings (Causes temporal).
    gp_temporal = [
        f
        for f in findings
        if f.get("finding_type") == "temporal_anomaly"
        and f.get("metric_id") == "gross_profit"
        and _norm_period(f.get("reporting_period")) == period
        and (f.get("extras") or {}).get("change_direction") == "INCREASE"
    ]
    ltb_temporal = [
        f
        for f in findings
        if f.get("finding_type") == "temporal_anomaly"
        and f.get("metric_id") == "long_term_borrowings"
        and _norm_period(f.get("reporting_period")) == period
        and (f.get("extras") or {}).get("change_direction") == "INCREASE"
    ]
    if gp_temporal and ltb_temporal:
        sc = _scenario_shell(
            scenario_id=f"scenario::{company_id}::combo::profit_up_borrowings_up::{period}",
            classification="contradictory_signals",
            title="Gross profit increase with long-term borrowings increase",
            metrics=["gross_profit", "long_term_borrowings"],
            period=period,
            company_direction="anomalous_increase",
            peer_direction="no_comparable_evidence",
            evidence_quality="company_only",
        )
        sc["supporting_finding_ids"] = [
            x
            for x in [gp_temporal[0].get("finding_id"), ltb_temporal[0].get("finding_id")]
            if x
        ]
        sc["interpretation"] = (
            "Own-history gross_profit increase co-occurs with long_term_borrowings increase "
            "in the same period. These are co-occurring historical signals — not proof that "
            "borrowings funded profit, or that leverage distress is present."
        )
        sc["competing_explanations"] = [
            "Investment / expansion funded by borrowings alongside operating profit growth.",
            "Independent movements in debt and profitability.",
            "Refinancing or classification changes in borrowings.",
        ]
        sc["cannot_conclude"] = [
            "No causal link is established between borrowings and gross profit.",
        ]
        sc["compatibility"] = "causes_indicator_combination"
        # Prefer anomalous labels when present.
        if (gp_temporal[0].get("extras") or {}).get("anomaly_classification") == "ANOMALOUS":
            sc["company_direction"] = "anomalous_increase"
        out.append(sc)

    # Finance cost with leverage (Causes finance_cost + Trust D/E or LTB).
    fc_temporal = [
        f
        for f in findings
        if f.get("finding_type") == "temporal_anomaly"
        and f.get("metric_id") == "finance_cost"
        and _norm_period(f.get("reporting_period")) == period
    ]
    if fc_temporal and (ltb_temporal or de_dir == "increasing"):
        fc = fc_temporal[0]
        sc = _scenario_shell(
            scenario_id=f"scenario::{company_id}::combo::finance_cost_leverage::{period}",
            classification="contradictory_signals"
            if de_dir == "decreasing" and ltb_temporal
            else "insufficient_evidence",
            title=(
                "Distinct movements in finance cost, long-term borrowings, and Mid-2 D/E"
            ),
            metrics=["finance_cost", "long_term_borrowings", "debt_to_equity_total_liabilities"],
            period=period,
            company_direction=_company_direction_from_temporal(fc),
            peer_direction="no_comparable_evidence",
            evidence_quality="company_only",
        )
        ids = [fc.get("finding_id")]
        if ltb_temporal:
            ids.append(ltb_temporal[0].get("finding_id"))
        ids.extend(de_ids)
        sc["supporting_finding_ids"] = [x for x in ids if x]
        de_lims = (
            _claim_quality(
                findings, metric_id="debt_to_equity_total_liabilities", period=period
            ).get("limitations")
            or []
        )
        sc["verification_limitations"] = [
            "finance_cost may use signed expense conventions; direction from Causes only.",
            "finance_cost (P&L expense), long_term_borrowings (balance-sheet line), and "
            "Mid-2 debt_to_equity_total_liabilities (TotalLiabilities/Equity) are distinct "
            "measures — not interchangeable.",
            *de_lims,
        ]
        fc_dir = _company_direction_from_temporal(fc)
        ltb_note = (
            "long_term_borrowings increased (Causes temporal line item)"
            if ltb_temporal
            else "long_term_borrowings temporal not present"
        )
        de_note = (
            f"Mid-2 TotalLiabilities/Equity {de_dir} "
            f"({de_vals[0] if len(de_vals) > 1 else 'n/a'} → "
            f"{de_vals[-1] if de_vals else 'n/a'})"
            if de_dir
            else "Mid-2 D/E YoY unavailable"
        )
        if de_dir == "decreasing" and ltb_temporal:
            sc["classification"] = "contradictory_signals"
            sc["scenario_classification"] = "contradictory_signals"
            sc["interpretation"] = (
                f"Three distinct signals are co-recorded, not equated: "
                f"(1) finance_cost {fc_dir} (Causes expense line; signed-expense caveats apply); "
                f"(2) {ltb_note}; "
                f"(3) {de_note}. "
                "These do not measure the same leverage concept and must not be narrated as one ratio."
            )
            sc["competing_explanations"] = [
                "Borrowings line-item rose while TotalLiabilities/Equity fell for independent reasons.",
                "Signed finance-cost artefacts without economic interest increase.",
                "Mid-2 D/E (TotalLiabilities/Equity) is not equal to long_term_borrowings or CCAI peer D/E.",
            ]
        else:
            sc["interpretation"] = (
                f"Distinct co-recorded signals: finance_cost {fc_dir}; {ltb_note}; {de_note}. "
                "Insufficient to claim a single unified leverage narrative."
            )
        sc["cannot_conclude"] = [
            "Do not equate finance_cost, long_term_borrowings, Mid-2 D/E, or CCAI peer D/E.",
        ]
        sc["compatibility"] = "mixed_leverage_indicators"
        out.append(sc)

    # Improving liquidity with revenue and/or margin pressure (describe each accurately).
    if cr_dir == "increasing" and (
        gpm_dir == "decreasing" or npm_dir == "decreasing" or rg_dir == "decreasing"
    ):
        margin_down = gpm_dir == "decreasing" or npm_dir == "decreasing"
        revenue_down = rg_dir == "decreasing"
        if revenue_down and not margin_down:
            title = "Improving liquidity alongside revenue decline (margins not deteriorating)"
            interpretation = (
                f"Current ratio {cr_dir} while revenue_growth is {rg_dir}. "
                f"Gross and net margins are not deteriorating "
                f"(GPM={gpm_dir}, NPM={npm_dir}). "
                "Do not describe profitability as weakening when margins are rising or stable; "
                "liquidity strength and revenue decline are separate observations."
            )
            competing = [
                "Working-capital build concurrent with softer top-line.",
                "Margin expansion or stability despite lower revenue (mix/cost), still not causal proof.",
            ]
        elif margin_down and not revenue_down:
            title = "Improving liquidity with margin pressure"
            interpretation = (
                f"Current ratio {cr_dir} while margin signals show pressure "
                f"(GPM={gpm_dir}, NPM={npm_dir}, revenue_growth={rg_dir}). "
                "Liquidity and profitability are separate dimensions."
            )
            competing = [
                "Working-capital build unrelated to margin quality.",
                "Margin pressure with still-adequate short-term coverage.",
            ]
        else:
            title = "Improving liquidity with revenue decline and margin pressure"
            interpretation = (
                f"Current ratio {cr_dir} while revenue_growth={rg_dir} and "
                f"margins show pressure (GPM={gpm_dir}, NPM={npm_dir}). "
                "Liquidity strength does not automatically offset these separate observations."
            )
            competing = [
                "Working-capital build unrelated to margin/revenue quality.",
                "Concurrent liquidity relief and operating pressure without a single mechanism.",
            ]
        sc = _scenario_shell(
            scenario_id=f"scenario::{company_id}::combo::liquidity_up_profit_pressure::{period}",
            classification="contradictory_signals",
            title=title,
            metrics=["current_ratio", "gross_profit_margin", "net_profit_margin", "revenue_growth"],
            period=period,
            company_direction=cr_dir,
            peer_direction="no_comparable_evidence",
            evidence_quality="company_only",
        )
        sc["supporting_finding_ids"] = [
            x for x in cr_ids + gpm_ids + npm_ids + rg_ids if x
        ]
        sc["interpretation"] = interpretation
        sc["competing_explanations"] = competing
        sc["cannot_conclude"] = [
            "No single health score merges liquidity, revenue, and profitability here.",
        ]
        sc["compatibility"] = "trust_indicator_combination"
        out.append(sc)

    # Explicit Mid-2 vs CCAI D/E guard scenario when both present.
    trust_de = metrics.get(("debt_to_equity_total_liabilities", "FY2025"))
    peer_de = [
        f
        for f in findings
        if f.get("finding_type") == "peer_anomaly" and _panel(f) == "debt_to_equity"
    ]
    if trust_de and peer_de:
        sc = _scenario_shell(
            scenario_id=f"scenario::{company_id}::guard::incompatible_de",
            classification="insufficient_evidence",
            title="Incompatible D/E definitions — not compared",
            metrics=[
                "debt_to_equity_total_liabilities",
                "debt_to_equity",
            ],
            period="FY2025",
            company_direction=de_dir or "unknown",
            peer_direction="no_comparable_evidence",
            evidence_quality="definition_incompatible",
        )
        sc["compatibility"] = "incompatible_definitions"
        sc["supporting_finding_ids"] = [
            x
            for x in [trust_de.get("finding_id"), peer_de[0].get("finding_id")]
            if x
        ]
        de_claim_lims = (
            _claim_quality(
                findings, metric_id="debt_to_equity_total_liabilities", period="FY2025"
            ).get("limitations")
            or []
        )
        sc["verification_limitations"] = [
            "Mid-2 TotalLiabilities/Equity ≠ CCAI interest-bearing-or-fallback D/E.",
            *de_claim_lims,
        ]
        sc["interpretation"] = (
            "Both Mid-2 and CCAI debt-to-equity artefacts exist, but definitions are "
            "incompatible. No company-vs-peer D/E scenario is formed."
        )
        sc["cannot_conclude"] = [
            "Any narrative equating these D/E ratios is unsupported.",
        ]
        out.append(sc)

    return out


def build_financial_scenarios(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
) -> dict[str, Any]:
    """Build deterministic scenario records for one company."""
    cid = str(company_id or "").upper()
    scoped = [f for f in findings if str(f.get("company_id") or "").upper() == cid]
    metrics = _metric_index(scoped)

    peers_by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for f in scoped:
        if f.get("finding_type") != "peer_anomaly":
            continue
        period = _norm_period(f.get("reporting_period"))
        panel = _panel(f)
        if period and panel and period in FOCUS_PERIODS:
            peers_by_key.setdefault((period, str(panel)), []).append(f)

    scenarios: list[dict[str, Any]] = []
    scenarios.extend(
        _build_exact_metric_scenarios(
            scoped, company_id=cid, metrics=metrics, peers_by_key=peers_by_key
        )
    )
    scenarios.extend(
        _build_related_temporal_peer_scenarios(
            scoped, company_id=cid, peers_by_key=peers_by_key
        )
    )
    scenarios.extend(
        _build_indicator_combination_scenarios(
            scoped, company_id=cid, metrics=metrics
        )
    )

    # Deterministic ordering.
    class_priority = {
        "contradictory_signals": 0,
        "company_specific_candidate": 1,
        "peer_aligned_candidate": 2,
        "industry_wide_candidate": 3,
        "insufficient_evidence": 4,
    }
    scenarios.sort(
        key=lambda s: (
            class_priority.get(s.get("scenario_classification"), 99),
            str(s.get("reporting_period") or ""),
            str(s.get("scenario_id") or ""),
        )
    )

    # SYS / missing CCAI guard: never emit peer_aligned or industry_wide without peers.
    has_ccai = any(f.get("finding_type") == "peer_anomaly" for f in scoped)
    if not has_ccai:
        for s in scenarios:
            if s.get("scenario_classification") in {
                "peer_aligned_candidate",
                "industry_wide_candidate",
                "company_specific_candidate",
            }:
                s["scenario_classification"] = "insufficient_evidence"
                s["peer_direction"] = "no_comparable_evidence"
                s["evidence_quality"] = "module_missing"
                s["cannot_conclude"] = list(
                    dict.fromkeys(
                        (s.get("cannot_conclude") or [])
                        + ["CCAI not integrated — peer scenario classes unavailable."]
                    )
                )
                s["interpretation"] = (
                    (s.get("interpretation") or "")
                    + " Peer-dependent classification suppressed (CCAI missing)."
                )

    # Never emit industry_wide from this engine (no peer cohort YoY).
    for s in scenarios:
        if s.get("scenario_classification") == "industry_wide_candidate":
            s["scenario_classification"] = "insufficient_evidence"
            s["industry_inferred_from_missing_anomaly"] = False
            s["cannot_conclude"] = list(
                dict.fromkeys(
                    (s.get("cannot_conclude") or [])
                    + [
                        "industry_wide_candidate requires peer cohort time-series; "
                        "not available in current FindingEnvelope set."
                    ]
                )
            )

    # Explicit multi-period references (FY2024 / FY2025 / FY2022, etc.).
    findings_by_id = {
        str(f["finding_id"]): f for f in scoped if f.get("finding_id")
    }
    for s in scenarios:
        _attach_periods_involved(s, findings_by_id)

    return {
        "company_id": cid,
        "scenario_count": len(scenarios),
        "scenarios": scenarios,
        "methodology": {
            "engine": "platform_kernel.dossier.scenario_synthesis",
            "deterministic": True,
            "llm_used": False,
            "reran_research": False,
            "causation_claimed": False,
            "scenario_classifications": sorted(SCENARIO_CLASSIFICATIONS),
            "company_directions": sorted(COMPANY_DIRECTIONS),
            "peer_directions": sorted(PEER_DIRECTIONS),
            "evidence_quality_labels": sorted(EVIDENCE_QUALITY_LABELS),
            "exact_compatible_map": {k: sorted(v) for k, v in EXACT_COMPATIBLE.items()},
            "related_family_map": {k: list(v) for k, v in RELATED_FAMILY.items()},
            "incompatible_pairs": [list(p) for p in sorted(INCOMPATIBLE_PAIRS)],
            "directional_field_meanings": {
                "causes_change_direction": "INCREASE|DECREASE own-history movement",
                "causes_anomaly_classification": "ANOMALOUS|WATCH unusualness severity",
                "ccai_anomaly_direction": (
                    "higher|lower cross-sectional company vs peers — NOT peer YoY trend"
                ),
                "trust_yoy": "Derived from FY2024 vs FY2025 financial_metric observed_value",
            },
            "notes": [
                "peer_aligned_candidate and industry_wide_candidate are not emitted "
                "without peer cohort time-series (unavailable today).",
                "Absence of a peer anomaly is never treated as industry-normal performance.",
                "Incompatible D/E definitions are never joined.",
                "Competing indicator combinations are explanations, not proven causes.",
            ],
        },
    }
