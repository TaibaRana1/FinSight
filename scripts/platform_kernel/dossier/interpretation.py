"""Company-level financial interpretation (Phase 3 Step 2).

Deterministic, evidence-grounded assessment over FindingEnvelope outputs.
Does not recalculate Trust / Causes / CCAI research.
Does not invent metrics. Does not use an LLM.

Assessment labels: strong | moderate | weak | mixed | insufficient_evidence
"""

from __future__ import annotations

from typing import Any

ASSESSMENTS = frozenset(
    {
        "strong",
        "moderate",
        "weak",
        "mixed",
        "insufficient_evidence",
    }
)

# Conventional working-capital bands for Mid-2 current_ratio *level* signals only.
# Documented heuristic — not a certified health score and not a peer comparison.
CURRENT_RATIO_STRONG_MIN = 1.5
CURRENT_RATIO_WEAK_MAX = 1.0

# Mid-2 Trust metric_ids (TotalLiabilities/Equity D/E — NOT CCAI peer D/E).
TRUST_METRIC_IDS = frozenset(
    {
        "gross_profit_margin",
        "net_profit_margin",
        "debt_to_equity_total_liabilities",
        "current_ratio",
        "revenue_growth",
        "revenue",
        "net_income",
    }
)

# CCAI panel metrics (definitions differ; never equate to Mid-2 D/E).
PEER_LIQUIDITY_PANELS = frozenset({"current_ratio", "quick_ratio"})
PEER_PROFIT_PANELS = frozenset(
    {"gross_profit_margin", "operating_profit_margin", "net_profit_margin"}
)
PEER_EARNINGS_QUALITY_PANELS = frozenset({"operating_cash_flow_to_net_profit"})
PEER_LEVERAGE_PANELS = frozenset({"debt_to_equity"})

FOCUS_PERIODS = frozenset({"FY2024", "FY2025"})

EVIDENCE_MAPPING = {
    "revenue_growth": {
        "trust_metric_id": "revenue_growth",
        "trust_claim_metric": "revenue_growth",
        "peer_panel": None,
        "temporal_metric": "revenue",
        "notes": "Mid-2 YoY growth; Causes uses line-item revenue separately.",
    },
    "gross_profit_margin": {
        "trust_metric_id": "gross_profit_margin",
        "peer_panel": "gross_profit_margin",
        "temporal_metric": "gross_profit",
        "notes": "Margin (Trust/CCAI) vs line-item gross_profit (Causes) — related, not identical.",
    },
    "net_profit_margin": {
        "trust_metric_id": "net_profit_margin",
        "peer_panel": "net_profit_margin",
        "temporal_metric": "profit_after_tax",
        "notes": "Trust NPM uses NetIncome/Revenue; CCAI uses profit_after_tax/revenue.",
    },
    "operating_profit_margin": {
        "trust_metric_id": None,
        "peer_panel": "operating_profit_margin",
        "temporal_metric": "operating_profit",
        "notes": "Not in Mid-2 Trust metric envelope for KOHC/SYS; peer panel only when CCAI present.",
    },
    "current_ratio": {
        "trust_metric_id": "current_ratio",
        "peer_panel": "current_ratio",
        "temporal_metric": None,
        "notes": "Same conceptual formula; still treat Trust value and peer anomaly as separate signals.",
    },
    "quick_ratio": {
        "trust_metric_id": None,
        "peer_panel": "quick_ratio",
        "notes": "CCAI-only in current envelopes.",
    },
    "debt_to_equity": {
        "trust_metric_id": "debt_to_equity_total_liabilities",
        "peer_panel": "debt_to_equity",
        "temporal_metric": "long_term_borrowings",
        "notes": (
            "INCOMPATIBLE DEFINITIONS: Mid-2 TotalLiabilities/Equity vs CCAI "
            "interest-bearing-or-fallback. Never merge as one ratio."
        ),
    },
    "finance_cost": {
        "trust_metric_id": None,
        "peer_panel": None,
        "temporal_metric": "finance_cost",
        "notes": "Causes temporal only in current envelopes.",
    },
    "cash_flow": {
        "trust_metric_id": None,
        "peer_panel": "operating_cash_flow_to_net_profit",
        "temporal_metric": "operating_cash_flow",
        "notes": "No Mid-2 financial_metric cash-flow envelope today; peer OCF/NP when CCAI present.",
    },
}


def _norm_period(value: Any) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip().upper()
    if text.startswith("FY"):
        return text
    if text.isdigit() and len(text) == 4:
        return f"FY{text}"
    return text


def _module_state(module_execution: dict[str, Any], module_id: str) -> str:
    return str((module_execution or {}).get(module_id, {}).get("state") or "not_integrated")


def _metric_index(findings: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for f in findings:
        if f.get("finding_type") != "financial_metric":
            continue
        mid = f.get("metric_id")
        period = _norm_period(f.get("reporting_period"))
        if not mid or not period:
            continue
        out[(str(mid), period)] = f
    return out


def _claim_reliability(
    findings: list[dict[str, Any]],
    *,
    metric_id: str,
    period: str,
) -> dict[str, Any]:
    """Best Trust claim honesty for a metric/period (prefer PDF-supported)."""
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
            "display_label": "Verification unavailable",
            "fully_verified": False,
            "finding_ids": [],
        }
    # Prefer fully verified, then supported agreement, else first.
    matches_sorted = sorted(
        matches,
        key=lambda f: (
            0 if f.get("status") == "supported" else 1,
            0 if (f.get("extras") or {}).get("fully_verified") else 1,
            str(f.get("finding_id") or ""),
        ),
    )
    best = matches_sorted[0]
    extras = best.get("extras") or {}
    return {
        "status": best.get("status"),
        "display_label": extras.get("display_label") or best.get("status"),
        "fully_verified": bool(extras.get("fully_verified")),
        "pdf_outcome": extras.get("pdf_outcome"),
        "agreement_status": extras.get("agreement_status"),
        "finding_ids": [f.get("finding_id") for f in matches if f.get("finding_id")],
    }


def _peer_direction(f: dict[str, Any]) -> str | None:
    extras = f.get("extras") or {}
    direction = extras.get("anomaly_direction") or extras.get("direction")
    if direction:
        return str(direction).strip().lower()
    title = str(f.get("title") or "").lower()
    if "— higher" in title or title.endswith("higher"):
        return "higher"
    if "— lower" in title or title.endswith("lower"):
        return "lower"
    return None


def _category_shell(category_id: str, title: str) -> dict[str, Any]:
    return {
        "category_id": category_id,
        "title": title,
        "assessment": "insufficient_evidence",
        "assessment_reason": "No primary evidence signals yet.",
        "supporting_evidence": [],
        "relevant_periods": [],
        "positive_signals": [],
        "negative_signals": [],
        "neutral_signals": [],
        "verification_limitations": [],
        "missing_information": [],
        "methodology_notes": [],
    }


def _peer_signal_quality(f: dict[str, Any]) -> dict[str, Any]:
    """Classify whether a peer anomaly may drive assessment counts.

    Attenuated peers are still listed for transparency but do not vote for
    strong/weak/mixed financial performance (evidence availability ≠ agreement;
    small samples elevate false-positive risk).
    """
    extras = f.get("extras") or {}
    evidence_available = extras.get("evidence_available")
    small = bool(extras.get("small_peer_group"))
    size = extras.get("peer_group_size")
    try:
        size_n = int(size) if size is not None else None
    except (TypeError, ValueError):
        size_n = None
    reasons: list[str] = []
    if evidence_available is False:
        reasons.append("source observation IDs unavailable (evidence_available=False)")
    if small:
        reasons.append("small_peer_group flag set")
    if size_n is not None and size_n < 3:
        reasons.append(f"peer_group_size={size_n} < 3")
    attenuated = bool(reasons)
    return {
        "attenuated": attenuated,
        "evidence_available": evidence_available,
        "small_peer_group": small,
        "peer_group_size": size_n,
        "reasons": reasons,
    }


def _append_signal(
    cat: dict[str, Any],
    *,
    text: str,
    polarity: str,
    primary: bool,
    critical: bool = False,
) -> tuple[int, int, int]:
    """Append a signal and return (pos_delta, neg_delta, critical_neg_delta).

    Only *primary* signals vote in assessment finalization.
    Attenuated / observational signals are listed but do not change counts.
    """
    if polarity == "positive":
        suffix = "" if primary else " [attenuated — incomplete evidence; not counted in assessment]"
        cat["positive_signals"].append(text + suffix)
        return (1, 0, 0) if primary else (0, 0, 0)
    if polarity == "negative":
        suffix = "" if primary else " [attenuated — incomplete evidence; not counted in assessment]"
        cat["negative_signals"].append(text + suffix)
        if primary and critical:
            return (0, 1, 1)
        return (0, 1, 0) if primary else (0, 0, 0)
    cat["neutral_signals"].append(text)
    return (0, 0, 0)


def _finalize_assessment(
    cat: dict[str, Any],
    *,
    pos: int,
    neg: int,
    has_any_signal: bool,
    critical_neg: int = 0,
    attenuated_only: bool = False,
) -> None:
    """Documented assessment rules (primary signals only).

    1. No primary signals → insufficient_evidence
       (missing modules / attenuated-only peers are not negative performance).
    2. Any critical negative with positives → mixed (cannot hide critical risk).
    3. Critical negatives alone → weak.
    4. Both pos and neg primary → mixed.
    5. pos>=2, neg==0 → strong; pos==1 → moderate.
    6. neg>=2, pos==0, no critical → weak (multiple adverse primaries).
    7. neg==1, pos==0, no critical → moderate (single non-critical adverse signal
       is not decisive weakness — symmetry with single positive → moderate).
    """
    if attenuated_only and not has_any_signal:
        cat["assessment"] = "insufficient_evidence"
        cat["assessment_reason"] = (
            "Only attenuated or observational signals present; incomplete evidence is "
            "not treated as financial under/over-performance."
        )
        return
    if not has_any_signal:
        cat["assessment"] = "insufficient_evidence"
        cat["assessment_reason"] = "No primary positive or negative evidence signals."
        return
    if critical_neg > 0 and pos > 0:
        cat["assessment"] = "mixed"
        cat["assessment_reason"] = (
            f"{critical_neg} critical negative primary signal(s) alongside {pos} "
            f"positive primary signal(s); critical negatives cannot be outweighed by "
            f"minor positives."
        )
        return
    if critical_neg > 0 and pos == 0:
        cat["assessment"] = "weak"
        cat["assessment_reason"] = (
            f"{critical_neg} critical negative primary signal(s) with no primary positives."
        )
        return
    if pos > 0 and neg > 0:
        cat["assessment"] = "mixed"
        cat["assessment_reason"] = (
            f"Conflicting primary signals (positive={pos}, negative={neg})."
        )
    elif pos >= 2 and neg == 0:
        cat["assessment"] = "strong"
        cat["assessment_reason"] = (
            f"{pos} primary positive signals and no primary negatives."
        )
    elif pos == 1 and neg == 0:
        cat["assessment"] = "moderate"
        cat["assessment_reason"] = (
            "Single primary positive signal and no primary negatives."
        )
    elif neg >= 2 and pos == 0:
        cat["assessment"] = "weak"
        cat["assessment_reason"] = (
            f"{neg} primary negative signals and no primary positives."
        )
    elif neg == 1 and pos == 0:
        cat["assessment"] = "moderate"
        cat["assessment_reason"] = (
            "Single non-critical primary negative signal; not treated as decisive weakness."
        )
    else:
        cat["assessment"] = "mixed"
        cat["assessment_reason"] = (
            f"Fallback mixed (positive={pos}, negative={neg}, critical_neg={critical_neg})."
        )


def _assess_liquidity(
    findings: list[dict[str, Any]],
    metrics: dict[tuple[str, str], dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("liquidity", "Liquidity")
    cat["methodology_notes"].append(
        f"Current-ratio level bands: strong if CR>={CURRENT_RATIO_STRONG_MIN}, "
        f"weak if CR<{CURRENT_RATIO_WEAK_MAX} (conventional heuristic only)."
    )
    cat["methodology_notes"].append(
        "Peer liquidity anomalies are statistical unusualness, not proof of financial health."
    )
    pos = neg = critical_neg = 0
    periods: set[str] = set()
    attenuated_seen = False

    cr25 = metrics.get(("current_ratio", "FY2025"))
    cr24 = metrics.get(("current_ratio", "FY2024"))
    if cr25 and isinstance(cr25.get("observed_value"), (int, float)):
        periods.add("FY2025")
        v = float(cr25["observed_value"])
        rel = _claim_reliability(findings, metric_id="current_ratio", period="FY2025")
        # Trust metric values remain primary financial signals; PDF honesty is separate.
        if not rel.get("fully_verified"):
            cat["verification_limitations"].append(
                f"Current ratio FY2025 verification is {rel.get('status')} "
                f"({rel.get('display_label')}); signal strength ≠ evidence reliability."
            )
        cat["supporting_evidence"].append(
            {
                "kind": "trust_metric",
                "metric_id": "current_ratio",
                "period": "FY2025",
                "value": v,
                "finding_id": cr25.get("finding_id"),
                "verification": rel,
                "counts_toward_assessment": True,
            }
        )
        if v >= CURRENT_RATIO_STRONG_MIN:
            dp, dn, dc = _append_signal(
                cat,
                text=(
                    f"Mid-2 current ratio FY2025={v:.2f} is at/above conventional strong band "
                    f"(>={CURRENT_RATIO_STRONG_MIN})."
                ),
                polarity="positive",
                primary=True,
            )
        elif v < CURRENT_RATIO_WEAK_MAX:
            dp, dn, dc = _append_signal(
                cat,
                text=(
                    f"Mid-2 current ratio FY2025={v:.2f} is below conventional weak band "
                    f"(<{CURRENT_RATIO_WEAK_MAX})."
                ),
                polarity="negative",
                primary=True,
                critical=True,
            )
        else:
            # Mid-band is observational only — not a weak/strong vote.
            dp, dn, dc = _append_signal(
                cat,
                text=(
                    f"Mid-2 current ratio FY2025={v:.2f} is between conventional weak and strong bands "
                    f"({CURRENT_RATIO_WEAK_MAX}–{CURRENT_RATIO_STRONG_MIN}); not counted as strength."
                ),
                polarity="neutral",
                primary=False,
            )
        pos += dp
        neg += dn
        critical_neg += dc

        if cr24 and isinstance(cr24.get("observed_value"), (int, float)):
            periods.add("FY2024")
            v24 = float(cr24["observed_value"])
            cat["supporting_evidence"].append(
                {
                    "kind": "trust_metric",
                    "metric_id": "current_ratio",
                    "period": "FY2024",
                    "value": v24,
                    "finding_id": cr24.get("finding_id"),
                    "counts_toward_assessment": True,
                }
            )
            if v > v24:
                dp, dn, dc = _append_signal(
                    cat,
                    text=f"Current ratio improved YoY ({v24:.2f} → {v:.2f}).",
                    polarity="positive",
                    primary=True,
                )
            elif v < v24:
                dp, dn, dc = _append_signal(
                    cat,
                    text=f"Current ratio declined YoY ({v24:.2f} → {v:.2f}).",
                    polarity="negative",
                    primary=True,
                )
            else:
                dp = dn = dc = 0
            pos += dp
            neg += dn
            critical_neg += dc
    else:
        cat["missing_information"].append(
            "Mid-2 current_ratio financial_metric not available for FY2025."
        )

    if _module_state(module_execution, "ccai") in {
        "completed_with_findings",
        "completed_no_findings",
    }:
        peer_hits = [
            f
            for f in findings
            if f.get("finding_type") == "peer_anomaly"
            and _norm_period(f.get("reporting_period")) in FOCUS_PERIODS
            and (f.get("extras") or {}).get("panel_metric") in PEER_LIQUIDITY_PANELS
        ]
        if not peer_hits and _module_state(module_execution, "ccai") == "completed_no_findings":
            cat["missing_information"].append(
                "CCAI integrated but no FY2024/FY2025 liquidity peer anomalies."
            )
        for f in peer_hits:
            panel = (f.get("extras") or {}).get("panel_metric")
            period = _norm_period(f.get("reporting_period"))
            direction = _peer_direction(f)
            quality = _peer_signal_quality(f)
            periods.add(period or "")
            if quality["attenuated"]:
                attenuated_seen = True
                for reason in quality["reasons"]:
                    cat["verification_limitations"].append(
                        f"Peer {panel} {period}: {reason}."
                    )
            cat["supporting_evidence"].append(
                {
                    "kind": "peer_anomaly",
                    "panel_metric": panel,
                    "period": period,
                    "direction": direction,
                    "finding_id": f.get("finding_id"),
                    "definition_note": "CCAI peer panel — not a Mid-2 Trust recalculation.",
                    "signal_quality": quality,
                    "counts_toward_assessment": not quality["attenuated"],
                }
            )
            primary = not quality["attenuated"]
            if direction == "higher":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative {panel} unusually high in {period} "
                        "(not proof of health)."
                    ),
                    polarity="positive",
                    primary=primary,
                )
            elif direction == "lower":
                dp, dn, dc = _append_signal(
                    cat,
                    text=f"Peer-relative {panel} unusually low in {period}.",
                    polarity="negative",
                    primary=primary,
                )
            else:
                dp = dn = dc = 0
            pos += dp
            neg += dn
            critical_neg += dc
    else:
        cat["missing_information"].append(
            "CCAI peer liquidity not integrated for this company."
        )

    if _module_state(module_execution, "ccai") not in {
        "completed_with_findings",
        "completed_no_findings",
    }:
        cat["missing_information"].append(
            "Quick ratio not available as a Mid-2 Trust metric envelope."
        )

    cat["relevant_periods"] = sorted(p for p in periods if p)
    _finalize_assessment(
        cat,
        pos=pos,
        neg=neg,
        has_any_signal=(pos + neg) > 0,
        critical_neg=critical_neg,
        attenuated_only=attenuated_seen and (pos + neg) == 0,
    )
    return cat


def _assess_solvency(
    findings: list[dict[str, Any]],
    metrics: dict[tuple[str, str], dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("solvency_leverage", "Solvency and leverage")
    cat["methodology_notes"].append(
        "Mid-2 debt_to_equity_total_liabilities uses TotalLiabilities/Equity. "
        "CCAI debt_to_equity uses interest-bearing-or-fallback — incompatible; never equated."
    )
    pos = neg = critical_neg = 0
    periods: set[str] = set()

    de25 = metrics.get(("debt_to_equity_total_liabilities", "FY2025"))
    de24 = metrics.get(("debt_to_equity_total_liabilities", "FY2024"))
    if de25 and isinstance(de25.get("observed_value"), (int, float)):
        periods.add("FY2025")
        v = float(de25["observed_value"])
        rel = _claim_reliability(
            findings, metric_id="debt_to_equity_total_liabilities", period="FY2025"
        )
        cat["supporting_evidence"].append(
            {
                "kind": "trust_metric",
                "metric_id": "debt_to_equity_total_liabilities",
                "period": "FY2025",
                "value": v,
                "finding_id": de25.get("finding_id"),
                "verification": rel,
                "definition": "TotalLiabilities/TotalEquity",
            }
        )
        if not rel.get("fully_verified"):
            cat["verification_limitations"].append(
                f"Mid-2 D/E FY2025 is not fully PDF-verified "
                f"(status={rel.get('status')}: {rel.get('display_label')}). "
                "Financial signal may be cited with reduced evidence reliability."
            )
        if de24 and isinstance(de24.get("observed_value"), (int, float)):
            periods.add("FY2024")
            v24 = float(de24["observed_value"])
            cat["supporting_evidence"].append(
                {
                    "kind": "trust_metric",
                    "metric_id": "debt_to_equity_total_liabilities",
                    "period": "FY2024",
                    "value": v24,
                    "finding_id": de24.get("finding_id"),
                    "verification": _claim_reliability(
                        findings,
                        metric_id="debt_to_equity_total_liabilities",
                        period="FY2024",
                    ),
                }
            )
            # Metric movement is a primary financial signal; PDF honesty is separate.
            if v < v24:
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Mid-2 TotalLiabilities/Equity declined YoY ({v24:.2f} → {v:.2f}) "
                        f"[reliability={rel.get('status')}]."
                    ),
                    polarity="positive",
                    primary=True,
                )
                pos += dp
                neg += dn
                critical_neg += dc
            elif v > v24:
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Mid-2 TotalLiabilities/Equity increased YoY ({v24:.2f} → {v:.2f}) "
                        f"[reliability={rel.get('status')}]."
                    ),
                    polarity="negative",
                    primary=True,
                )
                pos += dp
                neg += dn
                critical_neg += dc
    else:
        cat["missing_information"].append(
            "Mid-2 debt_to_equity_total_liabilities metric unavailable."
        )

    # Causes borrowings / finance cost (line items — not Mid-2 D/E).
    if _module_state(module_execution, "cause_identification") in {
        "completed_with_findings",
        "completed_no_findings",
    }:
        for f in findings:
            if f.get("finding_type") != "temporal_anomaly":
                continue
            if f.get("metric_id") not in {"long_term_borrowings", "finance_cost"}:
                continue
            if _norm_period(f.get("reporting_period")) not in FOCUS_PERIODS:
                continue
            periods.add(_norm_period(f.get("reporting_period")) or "")
            extras = f.get("extras") or {}
            classification = extras.get("anomaly_classification")
            direction = extras.get("change_direction")
            cat["supporting_evidence"].append(
                {
                    "kind": "temporal_anomaly",
                    "metric_id": f.get("metric_id"),
                    "period": f.get("reporting_period"),
                    "classification": classification,
                    "change_direction": direction,
                    "finding_id": f.get("finding_id"),
                }
            )
            if f.get("metric_id") == "long_term_borrowings" and classification == "ANOMALOUS":
                if direction == "INCREASE":
                    dp, dn, dc = _append_signal(
                        cat,
                        text=(
                            f"Own-history ANOMALOUS increase in long_term_borrowings "
                            f"({f.get('reporting_period')}) — leverage trend signal, "
                            "not distress proof."
                        ),
                        polarity="negative",
                        primary=True,
                        critical=True,
                    )
                    pos += dp
                    neg += dn
                    critical_neg += dc
                elif direction == "DECREASE":
                    dp, dn, dc = _append_signal(
                        cat,
                        text=(
                            f"Own-history ANOMALOUS decrease in long_term_borrowings "
                            f"({f.get('reporting_period')})."
                        ),
                        polarity="positive",
                        primary=True,
                    )
                    pos += dp
                    neg += dn
                    critical_neg += dc
            elif f.get("metric_id") == "finance_cost" and classification in {
                "ANOMALOUS",
                "WATCH",
            }:
                # Signed expense conventions — observational only; do not vote.
                cat["methodology_notes"].append(
                    "Finance-cost Causes rows may use signed expense conventions; "
                    "recorded as neutral unusualness, not a leverage vote."
                )
                _append_signal(
                    cat,
                    text=(
                        f"Own-history {classification} finance_cost movement in "
                        f"{f.get('reporting_period')} (direction={direction}); "
                        "not counted as leverage performance."
                    ),
                    polarity="neutral",
                    primary=False,
                )
    else:
        cat["missing_information"].append(
            "Causes temporal leverage signals not integrated for this company."
        )

    # Peer leverage — separate definition; attenuate incomplete evidence.
    attenuated_seen = False
    if _module_state(module_execution, "ccai") == "completed_with_findings":
        for f in findings:
            if f.get("finding_type") != "peer_anomaly":
                continue
            if (f.get("extras") or {}).get("panel_metric") not in PEER_LEVERAGE_PANELS:
                continue
            if _norm_period(f.get("reporting_period")) not in FOCUS_PERIODS:
                continue
            direction = _peer_direction(f)
            quality = _peer_signal_quality(f)
            periods.add(_norm_period(f.get("reporting_period")) or "")
            if quality["attenuated"]:
                attenuated_seen = True
                for reason in quality["reasons"]:
                    cat["verification_limitations"].append(
                        f"Peer debt_to_equity {f.get('reporting_period')}: {reason}."
                    )
            cat["supporting_evidence"].append(
                {
                    "kind": "peer_anomaly",
                    "panel_metric": "debt_to_equity",
                    "period": f.get("reporting_period"),
                    "direction": direction,
                    "finding_id": f.get("finding_id"),
                    "definition_note": (
                        "CCAI interest-bearing-or-fallback D/E — not Mid-2 TotalLiabilities/Equity."
                    ),
                    "signal_quality": quality,
                    "counts_toward_assessment": not quality["attenuated"],
                }
            )
            cat["methodology_notes"].append(
                "Peer D/E unusualness is recorded separately from Mid-2 leverage metrics."
            )
            primary = not quality["attenuated"]
            if direction == "lower":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative CCAI debt_to_equity unusually low in "
                        f"{f.get('reporting_period')} (incompatible definition vs Mid-2)."
                    ),
                    polarity="positive",
                    primary=primary,
                )
            elif direction == "higher":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative CCAI debt_to_equity unusually high in "
                        f"{f.get('reporting_period')} (incompatible definition vs Mid-2)."
                    ),
                    polarity="negative",
                    primary=primary,
                )
            else:
                dp = dn = dc = 0
            pos += dp
            neg += dn
            critical_neg += dc

    cat["relevant_periods"] = sorted(p for p in periods if p)
    _finalize_assessment(
        cat,
        pos=pos,
        neg=neg,
        has_any_signal=(pos + neg) > 0,
        critical_neg=critical_neg,
        attenuated_only=attenuated_seen and (pos + neg) == 0,
    )
    return cat


def _assess_profitability(
    findings: list[dict[str, Any]],
    metrics: dict[tuple[str, str], dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("profitability", "Profitability")
    pos = neg = critical_neg = 0
    periods: set[str] = set()
    attenuated_seen = False

    for mid, label in (
        ("gross_profit_margin", "Gross profit margin"),
        ("net_profit_margin", "Net profit margin"),
    ):
        m25 = metrics.get((mid, "FY2025"))
        m24 = metrics.get((mid, "FY2024"))
        if not m25 or not isinstance(m25.get("observed_value"), (int, float)):
            cat["missing_information"].append(f"Mid-2 {mid} FY2025 unavailable.")
            continue
        periods.add("FY2025")
        v = float(m25["observed_value"])
        rel = _claim_reliability(findings, metric_id=mid, period="FY2025")
        cat["supporting_evidence"].append(
            {
                "kind": "trust_metric",
                "metric_id": mid,
                "period": "FY2025",
                "value": v,
                "finding_id": m25.get("finding_id"),
                "verification": rel,
                "counts_toward_assessment": True,
            }
        )
        if not rel.get("fully_verified"):
            cat["verification_limitations"].append(
                f"{label} FY2025 verification status={rel.get('status')}."
            )
        if m24 and isinstance(m24.get("observed_value"), (int, float)):
            periods.add("FY2024")
            v24 = float(m24["observed_value"])
            if v > v24:
                dp, dn, dc = _append_signal(
                    cat,
                    text=f"{label} improved YoY ({v24:.2f} → {v:.2f}).",
                    polarity="positive",
                    primary=True,
                )
            elif v < v24:
                dp, dn, dc = _append_signal(
                    cat,
                    text=f"{label} declined YoY ({v24:.2f} → {v:.2f}).",
                    polarity="negative",
                    primary=True,
                )
            else:
                dp = dn = dc = 0
            pos += dp
            neg += dn
            critical_neg += dc

    rg = metrics.get(("revenue_growth", "FY2025"))
    if rg and isinstance(rg.get("observed_value"), (int, float)):
        periods.add("FY2025")
        g = float(rg["observed_value"])
        rel = _claim_reliability(findings, metric_id="revenue_growth", period="FY2025")
        cat["supporting_evidence"].append(
            {
                "kind": "trust_metric",
                "metric_id": "revenue_growth",
                "period": "FY2025",
                "value": g,
                "finding_id": rg.get("finding_id"),
                "verification": rel,
                "counts_toward_assessment": True,
            }
        )
        if g > 0:
            dp, dn, dc = _append_signal(
                cat,
                text=f"Revenue growth FY2025={g:.2f}%.",
                polarity="positive",
                primary=True,
            )
        elif g < 0:
            dp, dn, dc = _append_signal(
                cat,
                text=f"Revenue growth FY2025={g:.2f}% (decline).",
                polarity="negative",
                primary=True,
            )
        else:
            dp = dn = dc = 0
        pos += dp
        neg += dn
        critical_neg += dc
    else:
        cat["missing_information"].append("Mid-2 revenue_growth FY2025 unavailable.")

    # Causes gross profit anomaly (line item).
    if _module_state(module_execution, "cause_identification") == "completed_with_findings":
        for f in findings:
            if (
                f.get("finding_type") == "temporal_anomaly"
                and f.get("metric_id") == "gross_profit"
                and _norm_period(f.get("reporting_period")) in FOCUS_PERIODS
            ):
                extras = f.get("extras") or {}
                periods.add(_norm_period(f.get("reporting_period")) or "")
                cat["supporting_evidence"].append(
                    {
                        "kind": "temporal_anomaly",
                        "metric_id": "gross_profit",
                        "period": f.get("reporting_period"),
                        "classification": extras.get("anomaly_classification"),
                        "change_direction": extras.get("change_direction"),
                        "finding_id": f.get("finding_id"),
                        "note": "Line-item gross_profit — related to margin, not identical.",
                        "counts_toward_assessment": True,
                    }
                )
                if extras.get("anomaly_classification") == "ANOMALOUS" and extras.get(
                    "change_direction"
                ) == "INCREASE":
                    dp, dn, dc = _append_signal(
                        cat,
                        text=(
                            f"Own-history ANOMALOUS increase in gross_profit "
                            f"({f.get('reporting_period')})."
                        ),
                        polarity="positive",
                        primary=True,
                    )
                    pos += dp
                    neg += dn
                    critical_neg += dc

    if _module_state(module_execution, "ccai") == "completed_with_findings":
        for f in findings:
            if f.get("finding_type") != "peer_anomaly":
                continue
            panel = (f.get("extras") or {}).get("panel_metric")
            if panel not in PEER_PROFIT_PANELS:
                continue
            if _norm_period(f.get("reporting_period")) not in FOCUS_PERIODS:
                continue
            direction = _peer_direction(f)
            quality = _peer_signal_quality(f)
            periods.add(_norm_period(f.get("reporting_period")) or "")
            if quality["attenuated"]:
                attenuated_seen = True
                for reason in quality["reasons"]:
                    cat["verification_limitations"].append(
                        f"Peer {panel} {f.get('reporting_period')}: {reason}."
                    )
            cat["supporting_evidence"].append(
                {
                    "kind": "peer_anomaly",
                    "panel_metric": panel,
                    "period": f.get("reporting_period"),
                    "direction": direction,
                    "finding_id": f.get("finding_id"),
                    "signal_quality": quality,
                    "counts_toward_assessment": not quality["attenuated"],
                }
            )
            primary = not quality["attenuated"]
            if direction == "higher":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative {panel} unusually high in {f.get('reporting_period')} "
                        "(not automatic proof of health)."
                    ),
                    polarity="positive",
                    primary=primary,
                )
            elif direction == "lower":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative {panel} unusually low in {f.get('reporting_period')}."
                    ),
                    polarity="negative",
                    primary=primary,
                )
            else:
                dp = dn = dc = 0
            pos += dp
            neg += dn
            critical_neg += dc
    else:
        cat["missing_information"].append(
            "CCAI peer profitability panels not integrated for this company."
        )

    cat["missing_information"].append(
        "Operating profit / operating margin Mid-2 Trust metric envelopes are not present; "
        "OPM appears only via CCAI peer panels when available."
    )

    cat["relevant_periods"] = sorted(p for p in periods if p)
    _finalize_assessment(
        cat,
        pos=pos,
        neg=neg,
        has_any_signal=(pos + neg) > 0,
        critical_neg=critical_neg,
        attenuated_only=attenuated_seen and (pos + neg) == 0,
    )
    cat["missing_information"] = list(dict.fromkeys(cat["missing_information"]))
    return cat


def _assess_earnings_quality(
    findings: list[dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("earnings_quality", "Earnings quality")
    cat["methodology_notes"].append(
        "Cash-flow-to-profit peer ratios are not Mid-2 Trust cash-flow statements."
    )
    cat["methodology_notes"].append(
        "Attenuated peer OCF/NP findings (evidence_available=False or small peer sample) "
        "are listed for transparency but do not produce weak/strong performance labels."
    )
    pos = neg = critical_neg = 0
    periods: set[str] = set()
    attenuated_seen = False

    trust_cash = [
        f
        for f in findings
        if f.get("finding_type") == "financial_metric"
        and f.get("metric_id") in {"operating_cash_flow", "free_cash_flow"}
    ]
    if not trust_cash:
        cat["missing_information"].append(
            "No Mid-2 Trust cash-flow financial_metric envelopes available."
        )

    if _module_state(module_execution, "ccai") == "completed_with_findings":
        peers = [
            f
            for f in findings
            if f.get("finding_type") == "peer_anomaly"
            and (f.get("extras") or {}).get("panel_metric") in PEER_EARNINGS_QUALITY_PANELS
            and _norm_period(f.get("reporting_period")) in FOCUS_PERIODS
        ]
        if not peers:
            cat["missing_information"].append(
                "No FY2024/FY2025 CCAI operating_cash_flow_to_net_profit peer anomalies."
            )
        for f in peers:
            direction = _peer_direction(f)
            quality = _peer_signal_quality(f)
            periods.add(_norm_period(f.get("reporting_period")) or "")
            if quality["attenuated"]:
                attenuated_seen = True
                for reason in quality["reasons"]:
                    cat["verification_limitations"].append(
                        f"Peer OCF/NP {f.get('reporting_period')}: {reason}."
                    )
            cat["supporting_evidence"].append(
                {
                    "kind": "peer_anomaly",
                    "panel_metric": "operating_cash_flow_to_net_profit",
                    "period": f.get("reporting_period"),
                    "direction": direction,
                    "finding_id": f.get("finding_id"),
                    "observed_value": f.get("observed_value"),
                    "signal_quality": quality,
                    "counts_toward_assessment": not quality["attenuated"],
                }
            )
            primary = not quality["attenuated"]
            if direction == "higher":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative OCF/NP unusually high in {f.get('reporting_period')}."
                    ),
                    polarity="positive",
                    primary=primary,
                )
            elif direction == "lower":
                dp, dn, dc = _append_signal(
                    cat,
                    text=(
                        f"Peer-relative OCF/NP unusually low in {f.get('reporting_period')}."
                    ),
                    polarity="negative",
                    primary=primary,
                )
            else:
                dp = dn = dc = 0
            pos += dp
            neg += dn
            critical_neg += dc
    else:
        cat["missing_information"].append(
            "CCAI not integrated — cash-flow peer earnings-quality signals unavailable."
        )

    if _module_state(module_execution, "cause_identification") == "completed_with_findings":
        ocf_temporal = [
            f
            for f in findings
            if f.get("finding_type") == "temporal_anomaly"
            and f.get("metric_id") == "operating_cash_flow"
        ]
        if not ocf_temporal:
            cat["missing_information"].append(
                "No Causes operating_cash_flow temporal anomalies in envelope set."
            )

    cat["relevant_periods"] = sorted(p for p in periods if p)
    _finalize_assessment(
        cat,
        pos=pos,
        neg=neg,
        has_any_signal=(pos + neg) > 0,
        critical_neg=critical_neg,
        attenuated_only=attenuated_seen and (pos + neg) == 0,
    )
    return cat


def _assess_historical(
    findings: list[dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("historical_financial_changes", "Historical financial changes")
    if _module_state(module_execution, "cause_identification") not in {
        "completed_with_findings",
        "completed_no_findings",
    }:
        cat["missing_information"].append(
            "Causes temporal module not integrated — insufficient evidence for historical assessment."
        )
        cat["assessment"] = "insufficient_evidence"
        cat["assessment_reason"] = "Causes module not integrated."
        return cat

    pos = neg = critical_neg = 0
    periods: set[str] = set()
    temporals = [
        f
        for f in findings
        if f.get("finding_type") == "temporal_anomaly"
        and _norm_period(f.get("reporting_period")) in FOCUS_PERIODS
    ]
    if not temporals:
        cat["missing_information"].append(
            "No FY2024/FY2025 temporal anomalies in Causes envelopes."
        )
        cat["assessment"] = "insufficient_evidence"
        cat["assessment_reason"] = "No temporal anomalies in focus periods."
        return cat

    for f in temporals:
        extras = f.get("extras") or {}
        periods.add(_norm_period(f.get("reporting_period")) or "")
        classification = extras.get("anomaly_classification")
        direction = extras.get("change_direction")
        metric = f.get("metric_id")
        primary_vote = classification == "ANOMALOUS"
        cat["supporting_evidence"].append(
            {
                "kind": "temporal_anomaly",
                "metric_id": metric,
                "period": f.get("reporting_period"),
                "classification": classification,
                "change_direction": direction,
                "finding_id": f.get("finding_id"),
                "counts_toward_assessment": primary_vote
                and metric
                in {
                    "gross_profit",
                    "revenue",
                    "profit_after_tax",
                    "operating_profit",
                    "long_term_borrowings",
                    "short_term_borrowings",
                },
            }
        )
        # Classify improving vs deteriorating only for clearly signed economic directions.
        improving = False
        deteriorating = False
        critical = False
        if metric in {"gross_profit", "revenue", "profit_after_tax", "operating_profit"}:
            improving = direction == "INCREASE"
            deteriorating = direction == "DECREASE"
        elif metric in {"long_term_borrowings", "short_term_borrowings"}:
            improving = direction == "DECREASE"
            deteriorating = direction == "INCREASE"
            critical = deteriorating and classification == "ANOMALOUS"
        elif metric in {"cost_of_sales", "finance_cost", "administrative_expenses"}:
            cat["methodology_notes"].append(
                f"{metric} Causes values may use signed expense conventions; "
                "recorded as neutral unusualness, not an improving/deteriorating vote."
            )
            _append_signal(
                cat,
                text=(
                    f"Historical unusualness (observational): {classification} {metric} in "
                    f"{f.get('reporting_period')} ({direction})."
                ),
                polarity="neutral",
                primary=False,
            )
            continue

        label = f"{classification} {metric} in {f.get('reporting_period')} ({direction})"
        if classification == "WATCH":
            # WATCH is elevated attention, not a performance vote.
            _append_signal(
                cat,
                text=f"WATCH unusualness (not counted): {label}",
                polarity="neutral",
                primary=False,
            )
            continue
        if improving:
            dp, dn, dc = _append_signal(
                cat, text=label, polarity="positive", primary=primary_vote
            )
        elif deteriorating:
            dp, dn, dc = _append_signal(
                cat,
                text=label,
                polarity="negative",
                primary=primary_vote,
                critical=critical,
            )
        else:
            _append_signal(
                cat,
                text=f"Historical unusualness (unsigned direction): {label}",
                polarity="neutral",
                primary=False,
            )
            dp = dn = dc = 0
        pos += dp
        neg += dn
        critical_neg += dc

    cat["relevant_periods"] = sorted(p for p in periods if p)
    cat["methodology_notes"].append(
        "Historical anomalies are own-history unusualness, not proof of financial distress."
    )
    cat["methodology_notes"] = list(dict.fromkeys(cat["methodology_notes"]))
    _finalize_assessment(
        cat,
        pos=pos,
        neg=neg,
        has_any_signal=(pos + neg) > 0,
        critical_neg=critical_neg,
        attenuated_only=False,
    )
    return cat


def _assess_peer(
    findings: list[dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("peer_relative_position", "Peer-relative position")
    if _module_state(module_execution, "ccai") not in {
        "completed_with_findings",
        "completed_no_findings",
    }:
        cat["missing_information"].append(
            "CCAI not integrated — insufficient evidence for peer-relative assessment."
        )
        cat["assessment"] = "insufficient_evidence"
        cat["assessment_reason"] = "CCAI module not integrated."
        return cat

    peers = [
        f
        for f in findings
        if f.get("finding_type") == "peer_anomaly"
        and _norm_period(f.get("reporting_period")) in FOCUS_PERIODS
    ]
    if not peers:
        cat["missing_information"].append(
            "No FY2024/FY2025 peer anomalies available."
        )
        cat["assessment"] = "insufficient_evidence"
        cat["assessment_reason"] = "No peer anomalies in focus periods."
        return cat

    pos = neg = critical_neg = 0
    periods: set[str] = set()
    attenuated_seen = False
    for f in peers:
        panel = (f.get("extras") or {}).get("panel_metric")
        direction = _peer_direction(f)
        period = _norm_period(f.get("reporting_period"))
        quality = _peer_signal_quality(f)
        periods.add(period or "")
        if quality["attenuated"]:
            attenuated_seen = True
            for reason in quality["reasons"]:
                cat["verification_limitations"].append(
                    f"Peer {panel} {period}: {reason}."
                )
        cat["supporting_evidence"].append(
            {
                "kind": "peer_anomaly",
                "panel_metric": panel,
                "period": period,
                "direction": direction,
                "finding_id": f.get("finding_id"),
                "evidence_available": quality.get("evidence_available"),
                "signal_quality": quality,
                "counts_toward_assessment": not quality["attenuated"],
            }
        )
        # Favorable unusualness depends on metric family.
        favorable = None
        if panel in PEER_LIQUIDITY_PANELS | PEER_PROFIT_PANELS | PEER_EARNINGS_QUALITY_PANELS:
            favorable = direction == "higher"
        elif panel in PEER_LEVERAGE_PANELS:
            favorable = direction == "lower"
        primary = not quality["attenuated"]
        if favorable is True:
            dp, dn, dc = _append_signal(
                cat,
                text=f"{panel} unusually {direction} vs peers in {period}.",
                polarity="positive",
                primary=primary,
            )
        elif favorable is False:
            dp, dn, dc = _append_signal(
                cat,
                text=f"{panel} unusually {direction} vs peers in {period}.",
                polarity="negative",
                primary=primary,
            )
        else:
            dp = dn = dc = 0
        pos += dp
        neg += dn
        critical_neg += dc

    cat["relevant_periods"] = sorted(p for p in periods if p)
    cat["methodology_notes"].append(
        "Peer outperformance is statistical unusualness, not automatic financial health."
    )
    cat["methodology_notes"].append(
        "Incomplete peer evidence (evidence_available=False / small sample) is attenuated "
        "and does not vote for financial performance."
    )
    _finalize_assessment(
        cat,
        pos=pos,
        neg=neg,
        has_any_signal=(pos + neg) > 0,
        critical_neg=critical_neg,
        attenuated_only=attenuated_seen and (pos + neg) == 0,
    )
    return cat


def _assess_data_reliability(
    findings: list[dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    cat = _category_shell("data_reliability", "Data reliability")
    if _module_state(module_execution, "mid2_trust") not in {
        "completed_with_findings",
        "completed_no_findings",
    }:
        cat["missing_information"].append("Mid-2 Trust not integrated.")
        cat["assessment"] = "insufficient_evidence"
        return cat

    claims = [f for f in findings if f.get("finding_type") == "claim_verification"]
    if not claims:
        cat["missing_information"].append("No claim_verification findings.")
        cat["assessment"] = "insufficient_evidence"
        return cat

    by_status: dict[str, int] = {}
    for f in claims:
        st = str(f.get("status") or "unknown")
        by_status[st] = by_status.get(st, 0) + 1
        periods = _norm_period(f.get("reporting_period"))
        if periods:
            cat.setdefault("_periods", set()).add(periods)
        cat["supporting_evidence"].append(
            {
                "kind": "claim_verification",
                "claim_id": (f.get("extras") or {}).get("claim_id"),
                "metric_id": f.get("metric_id"),
                "period": f.get("reporting_period"),
                "status": f.get("status"),
                "display_label": (f.get("extras") or {}).get("display_label"),
                "fully_verified": (f.get("extras") or {}).get("fully_verified"),
                "finding_id": f.get("finding_id"),
            }
        )

    supported = by_status.get("supported", 0)
    inconclusive = by_status.get("inconclusive", 0)
    contradicted = by_status.get("contradicted", 0)
    unverifiable = by_status.get("unverifiable", 0) + by_status.get("not_checked", 0)

    cat["positive_signals"].append(
        f"{supported} claim(s) PDF-supported (fully_verified envelope status)."
    )
    if inconclusive:
        cat["negative_signals"].append(
            f"{inconclusive} claim(s) with inconclusive / partial PDF verification."
        )
        cat["verification_limitations"].append(
            "Inconclusive PDF verification must not be described as fully verified."
        )
    if contradicted:
        cat["negative_signals"].append(f"{contradicted} claim(s) contradicted.")
    if unverifiable:
        cat["negative_signals"].append(
            f"{unverifiable} claim(s) unverifiable or not checked."
        )

    restatements = [
        f for f in findings if f.get("finding_type") == "restatement_difference"
    ]
    if restatements:
        cat["negative_signals"].append(
            f"{len(restatements)} restatement/source difference record(s) present."
        )
        for f in restatements[:5]:
            cat["supporting_evidence"].append(
                {
                    "kind": "restatement_difference",
                    "title": f.get("title"),
                    "period": f.get("reporting_period"),
                    "finding_id": f.get("finding_id"),
                }
            )

    cat["relevant_periods"] = sorted(cat.pop("_periods", set()))
    pos = 1 if supported > 0 else 0
    neg = (1 if inconclusive else 0) + (1 if contradicted else 0) + (
        1 if restatements else 0
    )
    if contradicted:
        cat["assessment"] = "weak"
        cat["assessment_reason"] = (
            f"{contradicted} contradicted claim(s); PDF honesty gate fails."
        )
    elif inconclusive and supported:
        cat["assessment"] = "mixed"
        cat["assessment_reason"] = (
            f"{supported} supported and {inconclusive} inconclusive claim(s); "
            "inconclusive PDF evidence is never treated as fully verified."
        )
    elif supported and not inconclusive and not contradicted:
        cat["assessment"] = "strong" if not restatements else "moderate"
        cat["assessment_reason"] = (
            f"{supported} supported claim(s) with no inconclusive/contradicted statuses"
            + ("; restatement differences present." if restatements else ".")
        )
    elif supported:
        cat["assessment"] = "moderate"
        cat["assessment_reason"] = (
            f"{supported} supported claim(s) with residual verification limitations."
        )
    else:
        cat["assessment"] = "weak"
        cat["assessment_reason"] = (
            "No PDF-supported claims; verification limitations dominate."
        )
    cat["methodology_notes"].append(
        "Uses Phase 3 Step 1 Trust honesty statuses (PDF vs reference agreement)."
    )
    # Ensure assessment consistency with counts for finalize path used in tests
    if pos and neg and cat["assessment"] not in ASSESSMENTS:
        cat["assessment"] = "mixed"
        cat["assessment_reason"] = (
            f"Fallback mixed after reliability counts (pos={pos}, neg={neg})."
        )
    return cat


def _company_level_narrative(
    *,
    company_id: str,
    categories: dict[str, dict[str, Any]],
    module_execution: dict[str, Any],
) -> dict[str, Any]:
    improving: list[str] = []
    deteriorating: list[str] = []
    mixed: list[str] = []
    unusual_history: list[str] = []
    unusual_peers: list[str] = []
    reliable: list[str] = []
    cannot_conclude: list[str] = []

    for cid, cat in categories.items():
        assessment = cat.get("assessment")
        title = cat.get("title")
        if assessment == "insufficient_evidence":
            cannot_conclude.append(
                f"{title}: insufficient evidence "
                f"({'; '.join(cat.get('missing_information') or ['no signals'])})."
            )
            continue
        if assessment == "strong":
            improving.extend(cat.get("positive_signals") or [])
            reliable.append(f"{title} assessed strong from available signals.")
        elif assessment == "weak":
            deteriorating.extend(cat.get("negative_signals") or [])
        elif assessment == "mixed":
            mixed.append(f"{title}: mixed signals.")
            improving.extend((cat.get("positive_signals") or [])[:2])
            deteriorating.extend((cat.get("negative_signals") or [])[:2])
        elif assessment == "moderate":
            improving.extend(cat.get("positive_signals") or [])

        for lim in cat.get("verification_limitations") or []:
            cannot_conclude.append(f"{title}: {lim}")

    hist = categories.get("historical_financial_changes") or {}
    unusual_history.extend(hist.get("positive_signals") or [])
    unusual_history.extend(hist.get("negative_signals") or [])

    peer = categories.get("peer_relative_position") or {}
    unusual_peers.extend(peer.get("positive_signals") or [])
    unusual_peers.extend(peer.get("negative_signals") or [])

    # Reliability gate
    rel = categories.get("data_reliability") or {}
    if rel.get("assessment") in {"mixed", "weak"}:
        reliable.insert(
            0,
            "Data reliability is not uniformly strong; qualify metric conclusions accordingly.",
        )
        for sig in rel.get("negative_signals") or []:
            cannot_conclude.append(f"Reliability: {sig}")

    # Module gaps
    for mid, label in (
        ("cause_identification", "Temporal / Causes"),
        ("ccai", "CCAI peer"),
        ("mid2_trust", "Trust"),
    ):
        st = _module_state(module_execution, mid)
        if st in {"not_integrated", "integrated_not_run"}:
            cannot_conclude.append(
                f"{label} module state={st} — related conclusions unavailable."
            )

    bullets = [
        f"Company {company_id}: interpretation assembled from Trust metrics, "
        "Causes temporal anomalies, and CCAI peer anomalies without recomputation.",
        f"Category assessments: "
        + ", ".join(
            f"{c['category_id']}={c['assessment']}" for c in categories.values()
        )
        + ".",
    ]
    return {
        "improving": improving[:12],
        "deteriorating": deteriorating[:12],
        "mixed": mixed[:8],
        "unusual_vs_history": unusual_history[:12],
        "unusual_vs_peers": unusual_peers[:12],
        "reliable_conclusions": reliable[:8],
        "cannot_currently_conclude": list(dict.fromkeys(cannot_conclude))[:15],
        "bullets": bullets,
        "disclaimer": (
            "Deterministic template interpretation only. Anomalies are not proof of distress; "
            "peer outperformance is not automatic financial health; "
            "inconclusive PDF verification is never treated as full verification."
        ),
    }


def build_financial_interpretation(
    *,
    company_id: str,
    findings: list[dict[str, Any]],
    module_execution: dict[str, Any] | None = None,
    summaries: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build structured company-level interpretation from dossier findings."""
    cid = str(company_id or "").upper()
    module_execution = module_execution or {}
    findings = list(findings or [])
    metrics = _metric_index(findings)

    categories_list = [
        _assess_liquidity(findings, metrics, module_execution),
        _assess_solvency(findings, metrics, module_execution),
        _assess_profitability(findings, metrics, module_execution),
        _assess_earnings_quality(findings, module_execution),
        _assess_historical(findings, module_execution),
        _assess_peer(findings, module_execution),
        _assess_data_reliability(findings, module_execution),
    ]
    categories = {c["category_id"]: c for c in categories_list}
    narrative = _company_level_narrative(
        company_id=cid,
        categories=categories,
        module_execution=module_execution,
    )

    return {
        "company_id": cid,
        "engine": "platform_kernel.dossier.interpretation",
        "deterministic": True,
        "llm_used": False,
        "reran_research": False,
        "evidence_mapping": EVIDENCE_MAPPING,
        "focus_periods": sorted(FOCUS_PERIODS),
        "categories": categories_list,
        "company_level": narrative,
        "summaries_ref": {
            "verification_honesty_counts": (summaries or {}).get(
                "verification_honesty_counts"
            ),
            "basis": (summaries or {}).get("basis"),
            "currency": (summaries or {}).get("currency"),
        },
        "methodology": {
            "assessment_labels": sorted(ASSESSMENTS),
            "rules": [
                "Assessments use primary signal counts only; attenuated peers do not vote.",
                "Critical negatives cannot be outweighed by minor positives (result=mixed or weak).",
                "A single non-critical negative is moderate, not decisive weak (symmetric with single positive).",
                "supported envelope status requires PDF-backed Trust honesty from Step 1.",
                "Inconclusive PDF verification is never treated as fully verified.",
                "Mid-2 D/E and CCAI peer D/E are never treated as the same definition.",
                "Missing modules / attenuated-only peers yield insufficient_evidence, not weakness.",
                "WATCH and signed-expense temporal rows are neutral, not performance votes.",
                "Absolute current-ratio bands are documented heuristics only.",
            ],
            "current_ratio_bands": {
                "strong_min": CURRENT_RATIO_STRONG_MIN,
                "weak_max": CURRENT_RATIO_WEAK_MAX,
            },
            "primary_vs_attenuated": {
                "primary": "Trust metrics, ANOMALOUS signed temporal rows, peer anomalies with evidence_available!=False and peer_group_size>=3 (when size known).",
                "attenuated": "Peers with evidence_available=False, small_peer_group, or peer_group_size<3 — listed, not counted.",
                "neutral": "WATCH rows, finance_cost/cost_of_sales signed-expense unusualness, mid-band current ratio.",
            },
        },
    }
