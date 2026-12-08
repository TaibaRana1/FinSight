"""Cross-module dossier synthesis (Milestone 4).

Consumes FindingEnvelope dicts only. Does not rerun Trust / Causes / CCAI research.
Does not invent values, evidence, causes, fraud claims, or unified risk scores.

Metric linking rules:
- Exact-compatible IDs may be joined as same-definition overlaps.
- Related-family links join Causes line-items to CCAI ratio panels with explicit
  non-equivalence limitations (never treated as identical metrics).
- Mid-2 TotalLiabilities/Equity and CCAI interest-bearing-or-fallback D/E are
  explicitly incompatible and must never be joined as equivalent.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any


# Causes metric_id → CCAI panel_metric (related, NOT definition-equivalent).
RELATED_FAMILY: dict[str, tuple[str, ...]] = {
    "gross_profit": ("gross_profit_margin",),
    "operating_profit": ("operating_profit_margin",),
    "profit_after_tax": ("net_profit_margin", "operating_cash_flow_to_net_profit"),
    "operating_cash_flow": ("operating_cash_flow_to_net_profit",),
    "long_term_borrowings": ("debt_to_equity",),
    "short_term_borrowings": ("debt_to_equity",),
    "current_assets": ("current_ratio", "quick_ratio"),
    "current_liabilities": ("current_ratio", "quick_ratio"),
    "inventory": ("quick_ratio",),
    "revenue": ("gross_profit_margin", "operating_profit_margin", "net_profit_margin", "asset_turnover"),
}

# Exact-compatible pairs across modules (empty for Causes↔CCAI today; reserved).
EXACT_COMPATIBLE: dict[str, frozenset[str]] = {
    # Mid-2 Trust metric_id → allowed CCAI panel names (none for D/E).
    "current_ratio": frozenset({"current_ratio"}),
    "gross_profit_margin": frozenset({"gross_profit_margin"}),
    "net_profit_margin": frozenset({"net_profit_margin"}),
}

# Never treat these as the same definition.
INCOMPATIBLE_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("debt_to_equity_total_liabilities", "debt_to_equity"),
        ("debt_to_equity_total_liabilities", "peer_debt_to_equity_interest_bearing_or_fallback"),
        ("DebtToEquity", "debt_to_equity"),
    }
)

RELATIONSHIP_TYPES = frozenset(
    {
        "exact_metric_temporal_and_peer",
        "related_family_temporal_and_peer",
        "related_family_temporal_without_peer",
        "related_family_peer_without_temporal",
        "evidence_limitation_affects_interpretation",
        "small_peer_group_elevated_risk",
        "duplicate_finding_ids",
        "incompatible_metric_definitions_not_linked",
    }
)


def _panel(f: dict[str, Any]) -> str | None:
    extras = f.get("extras") or {}
    return extras.get("panel_metric") or None


def _norm_period(value: Any) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip().upper()
    if text.startswith("FY"):
        return text
    if text.isdigit() and len(text) == 4:
        return f"FY{text}"
    return text


def _ccai_key(f: dict[str, Any]) -> str | None:
    return _panel(f) or f.get("metric_id")


def _is_incompatible(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    pair = (a, b)
    rev = (b, a)
    return pair in INCOMPATIBLE_PAIRS or rev in INCOMPATIBLE_PAIRS


def detect_duplicate_finding_ids(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id: dict[str, list[str]] = defaultdict(list)
    for f in findings:
        fid = f.get("finding_id")
        if fid:
            by_id[str(fid)].append(str(f.get("source_module") or ""))
    out = []
    for fid, modules in by_id.items():
        if len(modules) > 1:
            out.append(
                {
                    "relationship_id": f"dup::{fid}",
                    "relationship_type": "duplicate_finding_ids",
                    "finding_ids": [fid],
                    "modules": modules,
                    "indicates": "Duplicate finding_id detected across emitted envelopes.",
                    "limitations": [
                        "Duplicate IDs must be investigated; synthesis does not merge them."
                    ],
                    "evidence_supported": False,
                }
            )
    return out


def _index_by_period_metric(
    findings: list[dict[str, Any]],
    *,
    finding_type: str,
    metric_fn,
) -> dict[tuple[str, str], list[dict[str, Any]]]:
    index: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for f in findings:
        if f.get("finding_type") != finding_type:
            continue
        period = _norm_period(f.get("reporting_period"))
        metric = metric_fn(f)
        if not period or not metric:
            continue
        index[(period, str(metric))].append(f)
    return index


def synthesize_relationships(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
) -> dict[str, Any]:
    """Build structured cross-module relationships for one company."""
    cid = company_id.upper()
    scoped = [f for f in findings if str(f.get("company_id") or "").upper() == cid]

    temporal = [
        f for f in scoped if f.get("finding_type") == "temporal_anomaly"
    ]
    peers = [f for f in scoped if f.get("finding_type") == "peer_anomaly"]
    trust_metrics = [
        f
        for f in scoped
        if f.get("finding_type") == "financial_metric"
        and f.get("source_module") == "mid2_trust"
    ]

    temporal_idx = _index_by_period_metric(
        temporal, finding_type="temporal_anomaly", metric_fn=lambda f: f.get("metric_id")
    )
    peer_idx = _index_by_period_metric(
        peers, finding_type="peer_anomaly", metric_fn=_ccai_key
    )

    relationships: list[dict[str, Any]] = []
    seen_rel: set[str] = set()

    def _add(rel: dict[str, Any]) -> None:
        rid = rel["relationship_id"]
        if rid in seen_rel:
            return
        seen_rel.add(rid)
        relationships.append(rel)

    # Exact-compatible Trust metric ↔ CCAI peer (rare; SYS has no CCAI).
    for tf in trust_metrics:
        mid = tf.get("metric_id")
        period = _norm_period(tf.get("reporting_period"))
        if not mid or not period:
            continue
        allowed = EXACT_COMPATIBLE.get(str(mid), frozenset())
        for panel in allowed:
            if _is_incompatible(str(mid), panel):
                _add(
                    {
                        "relationship_id": f"incompat::{cid}::{period}::{mid}::{panel}",
                        "relationship_type": "incompatible_metric_definitions_not_linked",
                        "company_id": cid,
                        "reporting_period": period,
                        "metrics": [mid, panel],
                        "finding_ids": [tf.get("finding_id")],
                        "indicates": (
                            "Metric definitions are incompatible; values must not be "
                            "compared as if identical."
                        ),
                        "limitations": [
                            "No analytical join performed for incompatible debt-to-equity definitions."
                        ],
                        "evidence_supported": True,
                    }
                )
                continue
            for pf in peer_idx.get((period, panel), []):
                _add(
                    {
                        "relationship_id": (
                            f"exact::{cid}::{period}::{mid}::{pf.get('finding_id')}"
                        ),
                        "relationship_type": "exact_metric_temporal_and_peer",
                        "company_id": cid,
                        "reporting_period": period,
                        "metrics": [mid, panel],
                        "finding_ids": [tf.get("finding_id"), pf.get("finding_id")],
                        "compatibility": "exact_definition",
                        "indicates": (
                            "Same company/period with definition-compatible Trust metric "
                            "and CCAI peer anomaly. Complementary perspectives only — "
                            "not mutual confirmation of fraud or misstatement."
                        ),
                        "limitations": [
                            "Exact ID compatibility does not prove causation or fraud.",
                            "Trust and peer methods remain distinct.",
                        ],
                        "evidence_supported": bool(
                            (pf.get("extras") or {}).get("evidence_available")
                        ),
                    }
                )

    # Related-family Causes temporal ↔ CCAI peer.
    covered_temporal_keys: set[tuple[str, str]] = set()
    covered_peer_keys: set[tuple[str, str]] = set()

    for (period, cause_metric), t_list in temporal_idx.items():
        related_panels = RELATED_FAMILY.get(str(cause_metric), ())
        for panel in related_panels:
            if _is_incompatible(str(cause_metric), panel):
                continue
            p_list = peer_idx.get((period, panel), [])
            if p_list:
                covered_temporal_keys.add((period, str(cause_metric)))
                covered_peer_keys.add((period, panel))
                for tf in t_list:
                    for pf in p_list:
                        _add(
                            {
                                "relationship_id": (
                                    f"family::{cid}::{period}::{cause_metric}::{panel}"
                                    f"::{tf.get('finding_id')}::{pf.get('finding_id')}"
                                ),
                                "relationship_type": "related_family_temporal_and_peer",
                                "company_id": cid,
                                "reporting_period": period,
                                "metrics": [cause_metric, panel],
                                "finding_ids": [tf.get("finding_id"), pf.get("finding_id")],
                                "compatibility": "related_family_not_equivalent",
                                "indicates": (
                                    f"Own-history movement in '{cause_metric}' and peer-relative "
                                    f"unusualness in related ratio '{panel}' for the same period. "
                                    "Related family only — not the same metric definition."
                                ),
                                "limitations": [
                                    "Line-item temporal anomalies are not identical to ratio peer anomalies.",
                                    "Do not claim one finding caused the other.",
                                    "Do not treat this as independent confirmation of fraud.",
                                    (
                                        "CCAI debt_to_equity prefers interest-bearing borrowings / equity "
                                        "with fallback; never equate to Mid-2 TotalLiabilities/Equity."
                                        if panel == "debt_to_equity"
                                        else "Preserve each module's methodology and evidence limits."
                                    ),
                                ],
                                "supporting_evidence": {
                                    "temporal_evidence_refs": tf.get("evidence_references") or [],
                                    "peer_evidence_refs": pf.get("evidence_references") or [],
                                    "peer_evidence_available": (pf.get("extras") or {}).get(
                                        "evidence_available"
                                    ),
                                },
                                "evidence_supported": bool(
                                    (tf.get("evidence_references") or [])
                                    or (pf.get("evidence_references") or [])
                                ),
                            }
                        )
            # else: defer temporal-without-peer to one record per temporal finding below

    # One temporal-without-peer record per temporal finding when none of its
    # related panels have a peer anomaly in the same period.
    for (period, cause_metric), t_list in temporal_idx.items():
        related_panels = RELATED_FAMILY.get(str(cause_metric), ())
        if not related_panels:
            continue
        if any(peer_idx.get((period, panel)) for panel in related_panels):
            continue
        for tf in t_list:
            _add(
                {
                    "relationship_id": (
                        f"family-t-only::{cid}::{period}::{cause_metric}"
                        f"::{tf.get('finding_id')}"
                    ),
                    "relationship_type": "related_family_temporal_without_peer",
                    "company_id": cid,
                    "reporting_period": period,
                    "metrics": [cause_metric, *related_panels],
                    "finding_ids": [tf.get("finding_id")],
                    "compatibility": "related_family_not_equivalent",
                    "indicates": (
                        f"Historical anomaly in '{cause_metric}' without Phase 14 peer "
                        f"anomalies for related ratios {list(related_panels)} in {period}."
                    ),
                    "limitations": [
                        "Absence of a peer anomaly is not proof of normality.",
                        "Related-family mapping is not an exact metric match.",
                    ],
                    "evidence_supported": bool(tf.get("evidence_references")),
                }
            )

    # Peer anomalies with no related temporal in same period (one per peer finding).
    for (period, panel), p_list in peer_idx.items():
        if (period, panel) in covered_peer_keys:
            continue
        cause_candidates = [
            cm for cm, panels in RELATED_FAMILY.items() if panel in panels
        ]
        has_related_temporal = any(
            (period, cm) in temporal_idx for cm in cause_candidates
        )
        if has_related_temporal:
            continue
        for pf in p_list:
            _add(
                {
                    "relationship_id": (
                        f"family-p-only::{cid}::{period}::{panel}::{pf.get('finding_id')}"
                    ),
                    "relationship_type": "related_family_peer_without_temporal",
                    "company_id": cid,
                    "reporting_period": period,
                    "metrics": [panel],
                    "finding_ids": [pf.get("finding_id")],
                    "compatibility": "related_family_not_equivalent",
                    "indicates": (
                        f"Peer-relative anomaly in '{panel}' for {period} without a "
                        "related-family own-history temporal anomaly in the Causes lane "
                        "for this period."
                    ),
                    "limitations": [
                        "Peer unusualness despite absent related temporal signal is not fraud.",
                        "Causes coverage may use different metrics than CCAI ratios.",
                    ],
                    "evidence_supported": bool(
                        (pf.get("extras") or {}).get("evidence_available")
                    ),
                }
            )

    # Evidence / small-peer limitations on peer findings.
    for pf in peers:
        extras = pf.get("extras") or {}
        period = _norm_period(pf.get("reporting_period"))
        panel = _ccai_key(pf)
        if extras.get("evidence_available") is False:
            _add(
                {
                    "relationship_id": f"evidence::{pf.get('finding_id')}",
                    "relationship_type": "evidence_limitation_affects_interpretation",
                    "company_id": cid,
                    "reporting_period": period,
                    "metrics": [panel] if panel else [],
                    "finding_ids": [pf.get("finding_id")],
                    "indicates": (
                        "Peer anomaly retained, but source-level observation IDs are incomplete; "
                        "interpret with reduced source traceability."
                    ),
                    "limitations": [
                        "Missing evidence is disclosed, not fabricated.",
                        "Peer statistics and methodology remain available in extras.",
                    ],
                    "evidence_supported": False,
                }
            )
        if extras.get("small_peer_group"):
            _add(
                {
                    "relationship_id": f"small-peer::{pf.get('finding_id')}",
                    "relationship_type": "small_peer_group_elevated_risk",
                    "company_id": cid,
                    "reporting_period": period,
                    "metrics": [panel] if panel else [],
                    "finding_ids": [pf.get("finding_id")],
                    "indicates": (
                        "Peer group size is below 3; false-positive risk is elevated."
                    ),
                    "limitations": [
                        "Original research output preserved; not discarded.",
                    ],
                    "evidence_supported": True,
                }
            )

    # Explicit incompatible Mid-2 D/E vs CCAI D/E notice when both exist for company.
    trust_de = [
        f
        for f in trust_metrics
        if f.get("metric_id") in {"debt_to_equity_total_liabilities", "DebtToEquity"}
    ]
    peer_de = [
        f
        for f in peers
        if _panel(f) == "debt_to_equity"
        or f.get("metric_id") == "peer_debt_to_equity_interest_bearing_or_fallback"
    ]
    if trust_de and peer_de:
        _add(
            {
                "relationship_id": f"incompat-de::{cid}",
                "relationship_type": "incompatible_metric_definitions_not_linked",
                "company_id": cid,
                "reporting_period": None,
                "metrics": [
                    "debt_to_equity_total_liabilities",
                    "peer_debt_to_equity_interest_bearing_or_fallback",
                ],
                "finding_ids": [trust_de[0].get("finding_id"), peer_de[0].get("finding_id")],
                "indicates": (
                    "Mid-2 Debt-to-Equity (Total Liabilities / Equity) is not equivalent to "
                    "CCAI peer debt-to-equity (interest-bearing or fallback). Not combined."
                ),
                "limitations": [
                    "Do not chart or narrate these as the same ratio.",
                ],
                "evidence_supported": True,
            }
        )

    relationships.extend(detect_duplicate_finding_ids(scoped))

    # Prefer actionable overlaps first in ordering.
    priority = {
        "exact_metric_temporal_and_peer": 0,
        "related_family_temporal_and_peer": 1,
        "evidence_limitation_affects_interpretation": 2,
        "small_peer_group_elevated_risk": 3,
        "related_family_peer_without_temporal": 4,
        "related_family_temporal_without_peer": 5,
        "incompatible_metric_definitions_not_linked": 6,
        "duplicate_finding_ids": 7,
    }
    relationships.sort(
        key=lambda r: (priority.get(r.get("relationship_type"), 99), r.get("relationship_id") or "")
    )

    # Phase 3 Step 3 — scenario reasoning (additive; preserves relationship records).
    from platform_kernel.dossier.scenario_synthesis import build_financial_scenarios

    scenario_block = build_financial_scenarios(scoped, company_id=cid)

    return {
        "company_id": cid,
        "relationship_count": len(relationships),
        "relationships": relationships,
        "scenario_count": scenario_block.get("scenario_count") or 0,
        "scenarios": scenario_block.get("scenarios") or [],
        "scenario_methodology": scenario_block.get("methodology") or {},
        "methodology": {
            "engine": "platform_kernel.dossier.synthesis",
            "deterministic": True,
            "llm_used": False,
            "reran_research": False,
            "unified_risk_score": False,
            "exact_compatible_map": {k: sorted(v) for k, v in EXACT_COMPATIBLE.items()},
            "related_family_map": {k: list(v) for k, v in RELATED_FAMILY.items()},
            "incompatible_pairs": [list(p) for p in sorted(INCOMPATIBLE_PAIRS)],
            "notes": [
                "Relationships require same company and compatible period.",
                "Related-family links are not exact metric equivalence.",
                "Statistical overlap is not causation or fraud confirmation.",
                "Scenarios add directional reasoning without replacing relationship records.",
            ],
        },
    }


def build_executive_summary(
    *,
    company: dict[str, Any],
    module_execution: dict[str, Any],
    findings: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    summaries: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic executive summary grounded in module outputs only."""
    cid = company.get("company_id")
    periods = sorted(
        {
            _norm_period(f.get("reporting_period"))
            for f in findings
            if _norm_period(f.get("reporting_period"))
        }
    )
    contributing = [
        {
            "module_id": mid,
            "state": (block or {}).get("state"),
            "finding_count": (block or {}).get("finding_count"),
            "label": (block or {}).get("label"),
        }
        for mid, block in (module_execution or {}).items()
        if (block or {}).get("state")
        in {"completed_with_findings", "completed_no_findings"}
    ]
    not_run = [
        {
            "module_id": mid,
            "state": (block or {}).get("state"),
            "detail": (block or {}).get("detail"),
        }
        for mid, block in (module_execution or {}).items()
        if (block or {}).get("state") in {"not_integrated", "integrated_not_run"}
    ]

    trust_summaries = [
        f for f in findings if f.get("finding_type") == "financial_trust_summary"
    ]
    verified = []
    for f in trust_summaries:
        if f.get("score_regime") == "claim_support_mid2_independent":
            verified.append(
                {
                    "finding_id": f.get("finding_id"),
                    "title": f.get("title"),
                    "status": f.get("status"),
                    "kind": "verified_claim_support_summary",
                }
            )
    for f in findings:
        if f.get("finding_type") == "claim_verification" and f.get("status") in {
            "contradicted",
            "unverifiable",
            "inconclusive",
            "not_checked",
            "unavailable",
        }:
            verified.append(
                {
                    "finding_id": f.get("finding_id"),
                    "title": f.get("title"),
                    "status": f.get("status"),
                    "kind": "verification_attention",
                    "display_label": (f.get("extras") or {}).get("display_label"),
                }
            )

    historical = [
        {
            "finding_id": f.get("finding_id"),
            "title": f.get("title"),
            "metric_id": f.get("metric_id"),
            "reporting_period": f.get("reporting_period"),
            "classification": (f.get("extras") or {}).get("anomaly_classification"),
        }
        for f in findings
        if f.get("finding_type") == "temporal_anomaly"
    ]
    peer = [
        {
            "finding_id": f.get("finding_id"),
            "title": f.get("title"),
            "metric_id": f.get("metric_id"),
            "panel_metric": (f.get("extras") or {}).get("panel_metric"),
            "reporting_period": f.get("reporting_period"),
            "evidence_available": (f.get("extras") or {}).get("evidence_available"),
            "small_peer_group": (f.get("extras") or {}).get("small_peer_group"),
        }
        for f in findings
        if f.get("finding_type") == "peer_anomaly"
    ]

    reliability_limitations = []
    for f in findings:
        for lim in f.get("limitations") or []:
            if lim not in reliability_limitations:
                reliability_limitations.append(lim)
        if f.get("finding_type") == "peer_anomaly" and not (f.get("extras") or {}).get(
            "evidence_available"
        ):
            msg = "One or more CCAI peer findings lack source observation IDs."
            if msg not in reliability_limitations:
                reliability_limitations.append(msg)

    overlap = [
        r
        for r in relationships
        if r.get("relationship_type")
        in {"exact_metric_temporal_and_peer", "related_family_temporal_and_peer"}
    ]
    evidence_gaps = [
        r
        for r in relationships
        if r.get("relationship_type") == "evidence_limitation_affects_interpretation"
    ]

    matters = []
    for f in findings:
        if f.get("finding_type") == "temporal_anomaly" and (f.get("extras") or {}).get(
            "anomaly_classification"
        ) == "ANOMALOUS":
            matters.append(
                {
                    "finding_id": f.get("finding_id"),
                    "reason": "Own-history ANOMALOUS classification from Causes research.",
                    "module": "cause_identification",
                }
            )
    for item in peer:
        if item.get("reporting_period") in {"FY2024", "FY2025"} or len(matters) < 8:
            matters.append(
                {
                    "finding_id": item.get("finding_id"),
                    "reason": (
                        "Peer-relative anomaly"
                        + (
                            " with incomplete source evidence"
                            if item.get("evidence_available") is False
                            else ""
                        )
                        + (
                            " and small peer group"
                            if item.get("small_peer_group")
                            else ""
                        )
                        + "."
                    ),
                    "module": "ccai",
                }
            )
    for f in findings:
        if f.get("finding_type") == "claim_verification" and f.get("status") in {
            "contradicted",
            "unverifiable",
            "inconclusive",
            "not_checked",
            "unavailable",
        }:
            label = (f.get("extras") or {}).get("display_label") or f.get("status")
            matters.append(
                {
                    "finding_id": f.get("finding_id"),
                    "reason": f"Trust claim status is {f.get('status')} ({label}).",
                    "module": "mid2_trust",
                }
            )

    # Deduplicate matters by finding_id, keep order.
    seen_m: set[str] = set()
    matters_unique = []
    for m in matters:
        fid = str(m.get("finding_id") or "")
        if not fid or fid in seen_m:
            continue
        seen_m.add(fid)
        matters_unique.append(m)

    bullets = []
    if contributing:
        bullets.append(
            "Modules contributing: "
            + ", ".join(
                f"{c['module_id']} ({c['state']}, n={c.get('finding_count')})"
                for c in contributing
            )
            + "."
        )
    if not_run:
        bullets.append(
            "Modules not contributing: "
            + ", ".join(f"{n['module_id']}={n['state']}" for n in not_run)
            + "."
        )
    if verified:
        bullets.append(
            f"{len(verified)} Trust verification/summary items highlighted from Mid-2 artefacts."
        )
    if historical:
        anomalous_n = sum(
            1 for h in historical if h.get("classification") == "ANOMALOUS"
        )
        bullets.append(
            f"{len(historical)} own-history temporal anomalies "
            f"({anomalous_n} ANOMALOUS) from Causes frozen research."
        )
    if peer:
        evid_gap = sum(1 for p in peer if p.get("evidence_available") is False)
        bullets.append(
            f"{len(peer)} CCAI Phase 14 peer anomalies (precomputed); "
            f"{evid_gap} with incomplete source observation IDs."
        )
    if overlap:
        bullets.append(
            f"{len(overlap)} cross-module related-family/exact overlaps identified "
            "(complementary perspectives — not causal proof)."
        )
    if evidence_gaps:
        bullets.append(
            f"{len(evidence_gaps)} findings have evidence limitations that reduce interpretability."
        )
    if not findings:
        bullets.append("No findings available from integrated modules for this company.")

    ind = (summaries or {}).get("independent") or {}
    if ind.get("claim_support_rate") is not None:
        bullets.insert(
            0,
            f"Mid-2 independent claim support rate: {ind.get('claim_support_rate')}% "
            "(claim support ≠ fraud risk score).",
        )

    return {
        "company_id": cid,
        "company_name": company.get("display_name") or cid,
        "reporting_periods_in_scope": periods,
        "modules_contributing": contributing,
        "modules_not_contributing": not_run,
        "verified_financial_observations": verified[:12],
        "important_historical_anomalies": historical[:12],
        "important_peer_anomalies": peer[:12],
        "financial_data_reliability_limitations": reliability_limitations[:12],
        "key_matters_requiring_further_review": matters_unique[:15],
        "relationship_highlights": [
            {
                "relationship_id": r.get("relationship_id"),
                "relationship_type": r.get("relationship_type"),
                "indicates": r.get("indicates"),
                "finding_ids": r.get("finding_ids"),
            }
            for r in overlap[:8]
        ],
        "bullets": bullets,
        "generated_from": "structured_module_outputs",
        "llm_used": False,
        "precomputed_sources": True,
        "disclaimer": (
            "This summary is assembled from integrated module outputs only. "
            "Statistical anomalies and suggested explanations are not proof of fraud "
            "or confirmed causation."
        ),
    }


def select_attention_findings(
    findings: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Key findings requiring analyst attention, with explicit reasons (no unified score)."""
    items: list[dict[str, Any]] = []
    by_id = {f.get("finding_id"): f for f in findings if f.get("finding_id")}

    def _add(fid: str | None, reason: str, priority: int) -> None:
        if not fid or fid not in by_id:
            return
        f = by_id[fid]
        items.append(
            {
                "finding_id": fid,
                "priority_band": priority,
                "reason": reason,
                "finding_type": f.get("finding_type"),
                "source_module": f.get("source_module"),
                "title": f.get("title"),
                "reporting_period": f.get("reporting_period"),
                "metric_id": f.get("metric_id"),
                "status": f.get("status"),
                "evidence_references": f.get("evidence_references") or [],
                "limitations": f.get("limitations") or [],
            }
        )

    for f in findings:
        if f.get("finding_type") == "claim_verification" and f.get("status") in {
            "contradicted",
            "unverifiable",
            "inconclusive",
            "not_checked",
            "unavailable",
        }:
            label = (f.get("extras") or {}).get("display_label") or f.get("status")
            _add(f.get("finding_id"), f"Trust claim is {f.get('status')} ({label}).", 1)
        if f.get("finding_type") == "temporal_anomaly" and (f.get("extras") or {}).get(
            "anomaly_classification"
        ) == "ANOMALOUS":
            _add(
                f.get("finding_id"),
                "Causes own-history classification is ANOMALOUS.",
                2,
            )
        if f.get("finding_type") == "peer_anomaly":
            extras = f.get("extras") or {}
            reason = "CCAI peer-relative anomaly (precomputed Phase 14)."
            if extras.get("evidence_available") is False:
                reason += " Source evidence incomplete."
            if extras.get("small_peer_group"):
                reason += " Small peer group elevates false-positive risk."
            pri = 2 if str(f.get("reporting_period")) in {"FY2024", "FY2025"} else 3
            _add(f.get("finding_id"), reason, pri)

    for r in relationships:
        if r.get("relationship_type") == "related_family_temporal_and_peer":
            for fid in r.get("finding_ids") or []:
                _add(
                    fid,
                    "Appears in a related-family temporal↔peer overlap (not causal proof).",
                    1,
                )

    # Deduplicate keeping best (lowest) priority.
    best: dict[str, dict[str, Any]] = {}
    for item in items:
        fid = item["finding_id"]
        if fid not in best or item["priority_band"] < best[fid]["priority_band"]:
            best[fid] = item
    ordered = sorted(
        best.values(),
        key=lambda x: (x["priority_band"], str(x.get("reporting_period") or ""), x["finding_id"]),
    )
    return ordered[:25]
