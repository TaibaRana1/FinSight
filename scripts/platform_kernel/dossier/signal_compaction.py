"""Evidence-preserving signal compaction (Phase 3 Step 4).

Additive dossier-level projections only. Does NOT modify, delete, or rebuild
Trust / Causes / CCAI findings or frozen artefacts.

Proposed grouping rules (documented before implementation)
---------------------------------------------------------
1. Genuine duplicates (same_observation):
   - Multiple Trust claim_verification rows for the same company, metric_id,
     reporting_period, and value_basis, with the *same* verification status
     family (all supported/fully_verified, or all inconclusive).
   - Example KOHC: C004 + C012 both supported current_ratio FY2025=3.31.
   - Example SYS: C001 + C005 both supported revenue FY2025.

2. Trust metric observation bundles (same_observation):
   - financial_metric + compatible claim_verification(s) for the same
     metric_id / period / value_basis.
   - Example KOHC/SYS: CurrentRatio FY2025 metric + supported claims.

3. Causes anomaly + explanation pairs (related_display — not merged evidence):
   - temporal_anomaly + cause_identification sharing anomaly_id / metric /
     period / reporting_basis.
   - Example KOHC: FY2025 gross_profit temporal + explanation.
   - Analytically distinct roles (detection vs suggested explanation) kept
     separate inside the group as supporting_findings lists.

4. Cross-module exact-compatible themes (related_display):
   - Trust observation for current_ratio / GPM / NPM displayed with CCAI peer
     anomaly for the same panel and period.
   - Never treated as one evidence item; peer rows go to supporting or
     conflicting lists with attenuated quality preserved.
   - Example KOHC: CR FY2025 Trust + peer current_ratio (evidence_available=False).

5. Conflict themes (conflict_theme):
   - Derived from existing contradictory_signals scenarios' finding IDs
     (no scenario classification changes).
   - Example KOHC: revenue decline vs margin expansion; GP↑ vs LTB↑.

Never merge:
- Mid-2 debt_to_equity_total_liabilities with CCAI debt_to_equity.
- Different fiscal periods.
- separate/standalone vs consolidated without matching basis.
- Signed expense metrics with revenue/profit metrics.
- Historical anomaly with peer anomaly as the same finding.
- Supported claims with inconclusive/unverifiable claims for the same metric.

SYS: Trust-only bundles; no fabricated Causes/CCAI groups; no peer conclusions.

Refinements (implemented — additive clarity only; grouping rules unchanged)
--------------------------------------------------------------------------
1. Explicit counts: original, unique represented, group-member slots,
   overlapping findings, uncompacted — never treat slots as unique findings.
2. same_observation wording distinguishes calculated metrics from verified /
   supporting report claims (identities remain separate).
3. All verification limitations retained with optional finding_id traceability;
   UI must not truncate.
4. Groups expose reporting_period plus periods_involved (and member periods);
   mixed FY labels are preserved, not silently collapsed.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from platform_kernel.dossier.synthesis import EXACT_COMPATIBLE, _norm_period, _panel

# Display-facing evidence roles (additive; bucket role remains supporting|
# conflicting|related for schema compatibility).
EVIDENCE_ROLE_CALCULATED_METRIC = "calculated_metric"
EVIDENCE_ROLE_SAME_VERIFIED_CLAIM = "same_verified_claim"
EVIDENCE_ROLE_SUPPORTING_REPORT_CLAIM = "supporting_report_claim"
EVIDENCE_ROLE_RELATED_PEER = "related_peer_observation"
EVIDENCE_ROLE_RELATED_TEMPORAL = "related_temporal_anomaly"
EVIDENCE_ROLE_RELATED_EXPLANATION = "related_temporal_explanation"
EVIDENCE_ROLE_CONFLICTING = "conflicting_signal"
EVIDENCE_ROLE_RELATED_DEFINITION = "related_definition_warning"

EVIDENCE_QUALITY_LABELS = frozenset(
    {
        "fully_supported",
        "mixed_evidence_quality",
        "verification_inconclusive",
        "attenuated_peer_evidence",
        "insufficient_sample",
        "company_only",
        "definition_incompatible",
        "unverified",
    }
)

COMPACTION_KINDS = frozenset(
    {
        "same_observation",
        "related_display",
        "conflict_theme",
    }
)

# Exact-compatible Trust metric_id ↔ CCAI panel for related_display themes.
_EXACT_THEME_METRICS = {
    "current_ratio": "current_ratio",
    "gross_profit_margin": "gross_profit_margin",
    "net_profit_margin": "net_profit_margin",
}


def _basis(f: dict[str, Any]) -> str:
    extras = f.get("extras") or {}
    raw = (
        extras.get("value_basis")
        or extras.get("reporting_basis")
        or extras.get("basis")
    )
    if raw is None or raw == "":
        return "unspecified"
    text = str(raw).strip().lower()
    # Treat standalone / separate as compatible labels for Mid-2 vs CCAI wording.
    if text in {"separate", "standalone"}:
        return "separate_or_standalone"
    if text in {"consolidated", "consol"}:
        return "consolidated"
    if text in {"restated", "restatement"}:
        return "restated"
    return text


def _bases_compatible(a: str, b: str) -> bool:
    if a == "unspecified" or b == "unspecified":
        # Allow pairing when one side lacks basis only within Trust metric+claim
        # bundles; callers may tighten further.
        return True
    return a == b


def _claim_quality_bucket(f: dict[str, Any]) -> str:
    extras = f.get("extras") or {}
    status = str(f.get("status") or "")
    if status == "supported" and extras.get("fully_verified"):
        return "supported"
    if status in {"inconclusive", "unverifiable", "not_checked", "unavailable"}:
        return "inconclusive"
    if status == "contradicted":
        return "contradicted"
    if status == "supported":
        return "supported_not_fully_verified"
    return status or "unknown"


def _peer_quality(f: dict[str, Any]) -> str:
    extras = f.get("extras") or {}
    if extras.get("evidence_available") is False:
        return "attenuated_peer_evidence"
    if extras.get("small_peer_group"):
        return "insufficient_sample"
    size = extras.get("peer_group_size")
    try:
        if size is not None and int(size) < 3:
            return "insufficient_sample"
    except (TypeError, ValueError):
        pass
    return "peer_signal"


def _worst_group_quality(labels: list[str]) -> str:
    """Never upgrade evidence quality; expose limitations transparently.

    `company_only` / `unverified` are neutral observation labels and do not
    dilute a more specific limitation (e.g. inconclusive verification).
    Combining a strong label (fully_supported) with a limitation yields
    mixed_evidence_quality.
    """
    unique = [x for x in dict.fromkeys(labels) if x]
    if not unique:
        return "unverified"
    # Drop neutral observation labels when a more specific quality exists.
    neutral = {"company_only", "unverified", "peer_signal"}
    specific = [u for u in unique if u not in neutral]
    if not specific:
        return unique[0]
    if len(specific) == 1:
        return specific[0]
    priority = [
        "definition_incompatible",
        "verification_inconclusive",
        "attenuated_peer_evidence",
        "insufficient_sample",
        "mixed_evidence_quality",
        "fully_supported",
    ]
    # Strong + limitation → mixed (never upgrade to fully_supported).
    if "fully_supported" in specific and any(
        s in {
            "verification_inconclusive",
            "attenuated_peer_evidence",
            "insufficient_sample",
            "definition_incompatible",
        }
        for s in specific
    ):
        return "mixed_evidence_quality"
    for label in priority:
        if label in specific:
            return label
    return "mixed_evidence_quality"


def _lim(text: str, *finding_ids: Any) -> dict[str, Any]:
    """Structured limitation with optional finding-id traceability."""
    fids = [str(x) for x in finding_ids if x]
    return {"text": str(text), "finding_ids": fids}


def _coerce_limitation_items(
    limitations: list[Any] | None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, tuple[str, ...]]] = set()
    for raw in limitations or []:
        if isinstance(raw, dict):
            text = str(raw.get("text") or "").strip()
            fids = [str(x) for x in (raw.get("finding_ids") or []) if x]
        else:
            text = str(raw or "").strip()
            fids = []
        if not text:
            continue
        key = (text, tuple(fids))
        if key in seen:
            continue
        seen.add(key)
        items.append({"text": text, "finding_ids": fids})
    return items


def _periods_from_members(members: list[dict[str, Any]]) -> list[str]:
    periods: list[str] = []
    for m in members:
        p = _norm_period(m.get("reporting_period"))
        if p and p not in periods:
            periods.append(p)
    periods.sort()
    return periods


def _member(
    f: dict[str, Any],
    *,
    role: str,
    evidence_quality: str,
    evidence_role: str | None = None,
) -> dict[str, Any]:
    extras = f.get("extras") or {}
    return {
        "finding_id": f.get("finding_id"),
        "finding_type": f.get("finding_type"),
        "source_module": f.get("source_module"),
        "title": f.get("title"),
        "status": f.get("status"),
        "metric_id": f.get("metric_id") or extras.get("panel_metric"),
        "reporting_period": f.get("reporting_period"),
        "role": role,
        "evidence_role": evidence_role or role,
        "evidence_quality": evidence_quality,
        "value_basis": _basis(f),
        "fully_verified": extras.get("fully_verified"),
        "evidence_available": extras.get("evidence_available"),
        "small_peer_group": extras.get("small_peer_group"),
        "display_label": extras.get("display_label"),
    }


def _group(
    *,
    group_id: str,
    kind: str,
    title: str,
    description: str,
    metric_id: str | None,
    period: str | None,
    members: list[dict[str, Any]],
    compaction_reason: str,
    verification_limitations: list[Any] | None = None,
    conflicting_notes: list[str] | None = None,
    periods_involved: list[str] | None = None,
) -> dict[str, Any]:
    supporting = [m for m in members if m.get("role") == "supporting"]
    conflicting = [m for m in members if m.get("role") == "conflicting"]
    related = [m for m in members if m.get("role") == "related"]
    qualities = [str(m.get("evidence_quality") or "unverified") for m in members]
    modules = sorted(
        {
            str(m.get("source_module"))
            for m in members
            if m.get("source_module")
        }
    )
    finding_ids = [m.get("finding_id") for m in members if m.get("finding_id")]
    lim_items = _coerce_limitation_items(verification_limitations)
    lim_texts = [item["text"] for item in lim_items]
    member_periods = _periods_from_members(members)
    involved = list(periods_involved) if periods_involved is not None else list(member_periods)
    # Always union member periods so historical rows are not dropped.
    for p in member_periods:
        if p not in involved:
            involved.append(p)
    involved = sorted({_norm_period(p) for p in involved if _norm_period(p)})
    return {
        "group_id": group_id,
        "compaction_kind": kind,
        "title": title,
        "description": description,
        "metric_id": metric_id,
        "reporting_period": period,
        "periods_involved": involved,
        "original_finding_ids": finding_ids,
        "source_modules": modules,
        # Per-group membership slots (may overlap across groups).
        "underlying_finding_count": len(finding_ids),
        "group_member_count": len(finding_ids),
        "supporting_findings": supporting,
        "conflicting_findings": conflicting,
        "related_findings": related,
        "verification_limitations": lim_texts,
        "verification_limitation_items": lim_items,
        "conflicting_notes": list(dict.fromkeys(conflicting_notes or [])),
        "evidence_quality": _worst_group_quality(qualities),
        "member_evidence_qualities": qualities,
        "compaction_reason": compaction_reason,
        "causation_claimed": False,
    }


def _index_findings(findings: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(f["finding_id"]): f for f in findings if f.get("finding_id")}


def _build_trust_observation_groups(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
    used: set[str],
) -> list[dict[str, Any]]:
    metrics = [
        f
        for f in findings
        if f.get("finding_type") == "financial_metric"
        and f.get("source_module") == "mid2_trust"
    ]
    claims = [
        f
        for f in findings
        if f.get("finding_type") == "claim_verification"
        and f.get("source_module") == "mid2_trust"
    ]
    groups: list[dict[str, Any]] = []

    # Bucket claims by metric/period/basis/quality.
    claim_buckets: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for c in claims:
        mid = c.get("metric_id")
        period = _norm_period(c.get("reporting_period"))
        if not mid or not period:
            continue
        key = (str(mid), period, _basis(c), _claim_quality_bucket(c))
        claim_buckets.setdefault(key, []).append(c)

    for metric in metrics:
        mid = str(metric.get("metric_id") or "")
        period = _norm_period(metric.get("reporting_period"))
        if not mid or not period:
            continue
        m_basis = _basis(metric)
        # Prefer supported claims; never mix supported with inconclusive in one bucket.
        matched_claims: list[dict[str, Any]] = []
        for (cm, cp, cb, cq), clist in claim_buckets.items():
            if cm != mid or cp != period:
                continue
            if not _bases_compatible(m_basis, cb):
                continue
            if cq in {"supported", "supported_not_fully_verified"}:
                matched_claims.extend(clist)
        # If no supported claims, allow inconclusive-only bundle for this metric.
        if not matched_claims:
            for (cm, cp, cb, cq), clist in claim_buckets.items():
                if cm != mid or cp != period:
                    continue
                if not _bases_compatible(m_basis, cb):
                    continue
                if cq == "inconclusive":
                    matched_claims.extend(clist)

        members = [
            _member(
                metric,
                role="supporting",
                evidence_quality="company_only",
                evidence_role=EVIDENCE_ROLE_CALCULATED_METRIC,
            )
        ]
        lims: list[dict[str, Any]] = []
        for c in matched_claims:
            bucket = _claim_quality_bucket(c)
            claim_id = (c.get("extras") or {}).get("claim_id")
            fid = c.get("finding_id")
            if bucket == "supported":
                q = "fully_supported"
            elif bucket == "inconclusive":
                q = "verification_inconclusive"
                lims.append(
                    _lim(
                        f"Claim {claim_id} status={c.get('status')} — "
                        "inconclusive PDF is never fully verified.",
                        fid,
                    )
                )
            else:
                q = "unverified"
                lims.append(
                    _lim(f"Claim {claim_id} status={c.get('status')}.", fid)
                )
            members.append(
                _member(
                    c,
                    role="supporting",
                    evidence_quality=q,
                    evidence_role=EVIDENCE_ROLE_SUPPORTING_REPORT_CLAIM,
                )
            )

        fid_metric = metric.get("finding_id")
        claim_ids = [c.get("finding_id") for c in matched_claims if c.get("finding_id")]
        if not claim_ids and fid_metric in used:
            continue
        # Skip singleton metric with no claims if already covered elsewhere.
        all_ids = [fid_metric, *claim_ids]
        if len([x for x in all_ids if x]) < 2:
            continue

        for fid in all_ids:
            if fid:
                used.add(str(fid))

        title = f"Trust {mid} ({period})"
        desc = (
            f"Calculated Mid-2 financial metric for {mid} in {period}"
            + (
                f", displayed with {len(matched_claims)} supporting annual-report "
                "claim verification record(s). The calculated metric and verified "
                "claims remain distinct evidence identities — not duplicate evidence "
                "of the same kind."
                if matched_claims
                else "."
            )
        )
        reason = (
            "Display grouping of a calculated financial_metric with same-period, "
            "same-basis supporting report claim_verification rows of one "
            "verification-quality family. Duplicate verified claims for one "
            "observation may share a group; the metric row is a calculated value, "
            "not a second PDF claim. Identities are preserved, not deleted."
        )
        groups.append(
            _group(
                group_id=f"compact::{company_id}::trust::{mid}::{period}::{m_basis}",
                kind="same_observation",
                title=title,
                description=desc,
                metric_id=mid,
                period=period,
                members=members,
                compaction_reason=reason,
                verification_limitations=lims,
            )
        )

    # Remaining duplicate claim-only buckets (no metric envelope).
    for (mid, period, basis, quality), clist in sorted(claim_buckets.items()):
        remaining = [c for c in clist if c.get("finding_id") not in used]
        if len(remaining) < 2:
            continue
        # Never mix qualities — bucket already quality-split.
        members = []
        lims: list[dict[str, Any]] = []
        for c in remaining:
            fid = c.get("finding_id")
            if quality == "supported":
                q = "fully_supported"
            elif quality == "inconclusive":
                q = "verification_inconclusive"
                lims.append(
                    _lim(
                        f"Claim {(c.get('extras') or {}).get('claim_id')} inconclusive; "
                        "not upgraded by compaction.",
                        fid,
                    )
                )
            else:
                q = "unverified"
            members.append(
                _member(
                    c,
                    role="supporting",
                    evidence_quality=q,
                    evidence_role=EVIDENCE_ROLE_SAME_VERIFIED_CLAIM,
                )
            )
            used.add(str(c.get("finding_id")))
        groups.append(
            _group(
                group_id=f"compact::{company_id}::claims::{mid}::{period}::{basis}::{quality}",
                kind="same_observation",
                title=f"Trust claims for {mid} ({period})",
                description=(
                    f"{len(remaining)} same verified claim observations for {mid} "
                    f"({period}, basis={basis}, quality={quality}). These are "
                    "duplicate claim_verification rows for one Trust claim observation — "
                    "not a calculated financial metric."
                ),
                metric_id=mid,
                period=period,
                members=members,
                compaction_reason=(
                    "Genuine duplicate claim_verification rows for one Trust claim "
                    "observation (same metric/period/basis/verification family)."
                ),
                verification_limitations=lims,
            )
        )
    return groups


def _build_causes_pairs(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
    used: set[str],
) -> list[dict[str, Any]]:
    temporals = [
        f for f in findings if f.get("finding_type") == "temporal_anomaly"
    ]
    explanations = [
        f for f in findings if f.get("finding_type") == "cause_identification"
    ]
    by_anomaly: dict[str, dict[str, Any]] = {}
    for f in temporals:
        aid = (f.get("extras") or {}).get("anomaly_id") or f.get("finding_id")
        by_anomaly[str(aid)] = f

    groups: list[dict[str, Any]] = []
    for exp in explanations:
        extras = exp.get("extras") or {}
        aid = str(extras.get("anomaly_id") or "")
        temporal = by_anomaly.get(aid)
        if not temporal:
            # Fallback match metric+period+basis
            mid = exp.get("metric_id")
            period = _norm_period(exp.get("reporting_period"))
            for t in temporals:
                if (
                    t.get("metric_id") == mid
                    and _norm_period(t.get("reporting_period")) == period
                    and _bases_compatible(_basis(t), _basis(exp))
                ):
                    temporal = t
                    break
        if not temporal:
            continue
        tids = [temporal.get("finding_id"), exp.get("finding_id")]
        if any(x in used for x in tids if x):
            # Still allow if only one used? Prefer skip to avoid double-counting.
            if all(x in used for x in tids if x):
                continue
        for fid in tids:
            if fid:
                used.add(str(fid))
        mid = str(temporal.get("metric_id") or exp.get("metric_id") or "")
        period = _norm_period(temporal.get("reporting_period"))
        classification = (temporal.get("extras") or {}).get("anomaly_classification")
        direction = (temporal.get("extras") or {}).get("change_direction")
        members = [
            _member(
                temporal,
                role="supporting",
                evidence_quality="company_only",
                evidence_role=EVIDENCE_ROLE_RELATED_TEMPORAL,
            ),
            _member(
                exp,
                role="related",
                evidence_quality="company_only",
                evidence_role=EVIDENCE_ROLE_RELATED_EXPLANATION,
            ),
        ]
        lims: list[dict[str, Any]] = []
        if mid in {"cost_of_sales", "finance_cost", "administrative_expenses"}:
            lims.append(
                _lim(
                    f"{mid} may use signed expense conventions; direction from Causes only.",
                    temporal.get("finding_id"),
                    exp.get("finding_id"),
                )
            )
        groups.append(
            _group(
                group_id=f"compact::{company_id}::causes::{mid}::{period}::{aid or temporal.get('finding_id')}",
                kind="related_display",
                title=f"Causes {classification or 'anomaly'}: {mid} ({period})",
                description=(
                    f"Related temporal anomaly ({classification} {mid}, {direction}) "
                    "with a related temporal explanation. Detection and explanation "
                    "remain distinct evidence identities."
                ),
                metric_id=mid,
                period=period,
                members=members,
                compaction_reason=(
                    "Related-display pair: temporal_anomaly + cause_identification "
                    "for the same anomaly_id/metric/period — not merged into one evidence item."
                ),
                verification_limitations=lims,
            )
        )
    return groups


def _build_exact_cross_module_themes(
    findings: list[dict[str, Any]],
    trust_groups: list[dict[str, Any]],
    *,
    company_id: str,
    used_theme_peers: set[str],
) -> list[dict[str, Any]]:
    """Attach peer anomalies as related_display alongside Trust observation groups.

    Does not mark peer findings as 'used' for uncompacted accounting of Causes —
    peers remain distinct; theme references them without deleting originals.
    """
    peers = [f for f in findings if f.get("finding_type") == "peer_anomaly"]
    by_panel_period: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for p in peers:
        panel = _panel(p)
        period = _norm_period(p.get("reporting_period"))
        if panel and period:
            by_panel_period.setdefault((str(panel), period), []).append(p)

    themes: list[dict[str, Any]] = []
    for tg in trust_groups:
        mid = tg.get("metric_id")
        period = tg.get("reporting_period")
        panel = _EXACT_THEME_METRICS.get(str(mid or ""))
        if not panel or not period:
            continue
        if panel not in EXACT_COMPATIBLE.get(str(mid), frozenset()):
            continue
        peer_list = by_panel_period.get((panel, str(period)), [])
        if not peer_list:
            continue
        # Rebuild members from trust group + peers.
        members = list(tg.get("supporting_findings") or []) + list(
            tg.get("related_findings") or []
        )
        # Members in trust group are dict projections already.
        lims: list[Any] = list(tg.get("verification_limitation_items") or [])
        if not lims:
            lims = list(tg.get("verification_limitations") or [])
        notes: list[str] = []
        for pf in peer_list:
            pq = _peer_quality(pf)
            used_theme_peers.add(str(pf.get("finding_id")))
            direction = (pf.get("extras") or {}).get("anomaly_direction")
            fid = pf.get("finding_id")
            # Peer unusualness is related context, not the same Trust observation.
            if pq == "attenuated_peer_evidence":
                lims.append(
                    _lim(
                        f"Peer {panel} {period}: evidence_available=False — attenuated; "
                        "not upgraded by compaction.",
                        fid,
                    )
                )
            elif pq == "insufficient_sample":
                lims.append(
                    _lim(
                        f"Peer {panel} {period}: small peer sample — not upgraded.",
                        fid,
                    )
                )
            members.append(
                _member(
                    pf,
                    role="related",
                    evidence_quality=pq,
                    evidence_role=EVIDENCE_ROLE_RELATED_PEER,
                )
            )
            notes.append(
                f"CCAI peer anomaly direction={direction} is a related peer observation "
                "(cross-sectional unusualness), not the same evidence item as the "
                "calculated Trust metric or supporting report claim."
            )
        themes.append(
            _group(
                group_id=f"compact::{company_id}::theme::{mid}::{period}",
                kind="related_display",
                title=f"{mid} — Trust observation with peer context ({period})",
                description=(
                    f"Calculated/verified Trust {mid} observation displayed with a "
                    f"related peer observation (CCAI {panel}) for the same period. "
                    "Findings remain analytically distinct identities."
                ),
                metric_id=str(mid),
                period=str(period),
                members=members,
                compaction_reason=(
                    "Related-display theme for exact-compatible Trust↔CCAI panel; "
                    "not a merged evidence item."
                ),
                verification_limitations=lims,
                conflicting_notes=notes,
            )
        )
    return themes


def _build_conflict_themes_from_scenarios(
    findings: list[dict[str, Any]],
    scenarios: list[dict[str, Any]],
    *,
    company_id: str,
) -> list[dict[str, Any]]:
    by_id = _index_findings(findings)
    groups: list[dict[str, Any]] = []
    for sc in scenarios or []:
        if sc.get("scenario_classification") != "contradictory_signals":
            continue
        ids = [x for x in (sc.get("supporting_finding_ids") or []) if x in by_id]
        if len(ids) < 2:
            continue
        members = []
        sc_lims = list(sc.get("verification_limitations") or [])
        for fid in ids:
            f = by_id[fid]
            ft = f.get("finding_type")
            if ft == "claim_verification":
                bucket = _claim_quality_bucket(f)
                q = (
                    "fully_supported"
                    if bucket == "supported"
                    else "verification_inconclusive"
                    if bucket == "inconclusive"
                    else "unverified"
                )
                evidence_role = EVIDENCE_ROLE_SUPPORTING_REPORT_CLAIM
            elif ft == "peer_anomaly":
                q = _peer_quality(f)
                evidence_role = EVIDENCE_ROLE_RELATED_PEER
            elif ft == "financial_metric":
                q = "company_only"
                evidence_role = EVIDENCE_ROLE_CALCULATED_METRIC
            elif ft == "temporal_anomaly":
                q = "company_only"
                evidence_role = EVIDENCE_ROLE_RELATED_TEMPORAL
            elif ft == "cause_identification":
                q = "company_only"
                evidence_role = EVIDENCE_ROLE_RELATED_EXPLANATION
            else:
                q = "company_only"
                evidence_role = EVIDENCE_ROLE_CONFLICTING
            # All members listed as conflicting relative to each other in a conflict theme.
            members.append(
                _member(
                    f,
                    role="conflicting",
                    evidence_quality=q,
                    evidence_role=evidence_role,
                )
            )
        lims = [_lim(text, *ids) for text in sc_lims]
        sc_periods = [
            _norm_period(p)
            for p in (sc.get("periods_involved") or [])
            if _norm_period(p)
        ]
        groups.append(
            _group(
                group_id=f"compact::{company_id}::conflict::{sc.get('scenario_id')}",
                kind="conflict_theme",
                title=sc.get("title") or "Conflicting financial signals",
                description=(
                    (sc.get("interpretation") or "")
                    + " Compaction preserves opposing evidence without averaging."
                ).strip(),
                metric_id=",".join(sc.get("metrics_involved") or []) or None,
                period=_norm_period(sc.get("reporting_period")),
                members=members,
                compaction_reason=(
                    "Conflict theme projected from existing contradictory_signals "
                    "scenario finding IDs — scenario classifications unchanged."
                ),
                verification_limitations=lims,
                conflicting_notes=list(sc.get("competing_explanations") or [])
                + list(sc.get("cannot_conclude") or []),
                periods_involved=sc_periods or None,
            )
        )
    return groups


def _build_incompatible_de_group(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
) -> list[dict[str, Any]]:
    trust_de = [
        f
        for f in findings
        if f.get("finding_type") in {"financial_metric", "claim_verification"}
        and f.get("metric_id") == "debt_to_equity_total_liabilities"
    ]
    peer_de = [
        f
        for f in findings
        if f.get("finding_type") == "peer_anomaly" and _panel(f) == "debt_to_equity"
    ]
    if not trust_de or not peer_de:
        return []
    members = []
    lims: list[dict[str, Any]] = [
        _lim(
            "Mid-2 TotalLiabilities/Equity ≠ CCAI interest-bearing-or-fallback D/E — not merged."
        )
    ]
    for f in trust_de:
        fid = f.get("finding_id")
        if f.get("finding_type") == "claim_verification":
            q = (
                "verification_inconclusive"
                if _claim_quality_bucket(f) == "inconclusive"
                else "fully_supported"
                if _claim_quality_bucket(f) == "supported"
                else "unverified"
            )
            if q == "verification_inconclusive":
                lims.append(
                    _lim(
                        f"Trust D/E claim {(f.get('extras') or {}).get('claim_id')} remains inconclusive.",
                        fid,
                    )
                )
            evidence_role = EVIDENCE_ROLE_SUPPORTING_REPORT_CLAIM
        else:
            q = "company_only"
            evidence_role = EVIDENCE_ROLE_CALCULATED_METRIC
        members.append(
            _member(
                f,
                role="related",
                evidence_quality=q,
                evidence_role=evidence_role,
            )
        )
    for f in peer_de:
        fid = f.get("finding_id")
        pq = _peer_quality(f)
        members.append(
            _member(
                f,
                role="related",
                evidence_quality=pq,
                evidence_role=EVIDENCE_ROLE_RELATED_DEFINITION,
            )
        )
        if pq == "attenuated_peer_evidence":
            lims.append(
                _lim("CCAI peer D/E evidence_available=False — attenuated.", fid)
            )
    member_periods = _periods_from_members(members)
    # Prefer a primary reporting period when only one period is present; keep
    # None when multiple periods participate so UI must show periods_involved.
    primary_period = member_periods[0] if len(member_periods) == 1 else None
    group = _group(
        group_id=f"compact::{company_id}::incompatible_de",
        kind="related_display",
        title="Incompatible D/E definitions (not merged)",
        description=(
            "Trust TotalLiabilities/Equity (calculated metric / supporting report "
            "claims) and CCAI peer debt_to_equity are shown together only to warn "
            "they must not be compared as one ratio. Periods involved are preserved "
            "explicitly; historical findings are not relabeled."
        ),
        metric_id="debt_to_equity_incompatible",
        period=primary_period,
        members=members,
        compaction_reason=(
            "Definition-incompatible D/E artefacts kept in one display warning group "
            "without merging evidence."
        ),
        verification_limitations=lims,
        periods_involved=member_periods,
    )
    # Force definition-incompatible label — never imply a merged comparable ratio.
    group["evidence_quality"] = "definition_incompatible"
    group["member_evidence_qualities"] = [
        str(m.get("evidence_quality") or "unverified") for m in members
    ]
    return [group]


def compact_signals(
    findings: list[dict[str, Any]],
    *,
    company_id: str,
    scenarios: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build compact signal groups from FindingEnvelope projections."""
    cid = str(company_id or "").upper()
    scoped = [f for f in findings if str(f.get("company_id") or "").upper() == cid]
    original_ids = [f.get("finding_id") for f in scoped if f.get("finding_id")]
    used: set[str] = set()

    trust_groups = _build_trust_observation_groups(scoped, company_id=cid, used=used)
    causes_groups = _build_causes_pairs(scoped, company_id=cid, used=used)
    theme_peers: set[str] = set()
    themes = _build_exact_cross_module_themes(
        scoped, trust_groups, company_id=cid, used_theme_peers=theme_peers
    )
    # Prefer themes over raw trust groups when a theme was built for same metric/period.
    theme_keys = {
        (t.get("metric_id"), t.get("reporting_period")) for t in themes
    }
    trust_kept = [
        g
        for g in trust_groups
        if (g.get("metric_id"), g.get("reporting_period")) not in theme_keys
    ]
    conflicts = _build_conflict_themes_from_scenarios(
        scoped, scenarios or [], company_id=cid
    )
    incompat = _build_incompatible_de_group(scoped, company_id=cid)

    groups = trust_kept + causes_groups + themes + conflicts + incompat

    # Deterministic sort.
    kind_priority = {"conflict_theme": 0, "related_display": 1, "same_observation": 2}
    groups.sort(
        key=lambda g: (
            kind_priority.get(str(g.get("compaction_kind")), 99),
            str(g.get("reporting_period") or ""),
            str(g.get("group_id") or ""),
        )
    )

    membership_ids: list[str] = []
    for g in groups:
        for fid in g.get("original_finding_ids") or []:
            if fid:
                membership_ids.append(str(fid))
    membership_counts = Counter(membership_ids)
    represented = set(membership_counts)
    overlapping_ids = sorted(fid for fid, n in membership_counts.items() if n > 1)
    group_member_count = len(membership_ids)

    uncompacted = [
        {
            "finding_id": f.get("finding_id"),
            "finding_type": f.get("finding_type"),
            "source_module": f.get("source_module"),
            "title": f.get("title"),
            "metric_id": f.get("metric_id") or (f.get("extras") or {}).get("panel_metric"),
            "reporting_period": f.get("reporting_period"),
            "reason": "No safe same-observation or related-display grouping applied.",
        }
        for f in scoped
        if f.get("finding_id") and str(f.get("finding_id")) not in represented
    ]

    counts = {
        "original_finding_count": len(original_ids),
        "unique_findings_represented": len(represented),
        "group_member_count": group_member_count,
        "overlapping_finding_count": len(overlapping_ids),
        "uncompacted_finding_count": len(uncompacted),
        "compact_group_count": len(groups),
    }

    return {
        "company_id": cid,
        "original_finding_count": counts["original_finding_count"],
        "compact_group_count": counts["compact_group_count"],
        # Legacy alias: unique findings represented (never sum of memberships).
        "findings_represented_in_groups": counts["unique_findings_represented"],
        "unique_findings_represented": counts["unique_findings_represented"],
        "group_member_count": counts["group_member_count"],
        "overlapping_finding_count": counts["overlapping_finding_count"],
        "overlapping_finding_ids": overlapping_ids,
        "uncompacted_finding_count": counts["uncompacted_finding_count"],
        "counts": counts,
        "groups": groups,
        "uncompacted_findings": uncompacted,
        "methodology": {
            "engine": "platform_kernel.dossier.signal_compaction",
            "deterministic": True,
            "llm_used": False,
            "modifies_source_findings": False,
            "numeric_confidence_scores": False,
            "compaction_kinds": sorted(COMPACTION_KINDS),
            "evidence_quality_labels": sorted(EVIDENCE_QUALITY_LABELS),
            "count_semantics": (
                "original_finding_count = all source findings; "
                "unique_findings_represented = distinct finding_ids in any group; "
                "group_member_count = membership slots across groups (may exceed unique); "
                "overlapping_finding_count = findings present in more than one group; "
                "uncompacted_finding_count = findings in no group. "
                "Never treat group_member_count as unique findings."
            ),
            "rules": [
                "Same-observation groups require same company, period, compatible basis, "
                "compatible metric definition, and matching verification-quality family.",
                "Calculated financial metrics and verified report claims remain distinct "
                "evidence identities even when displayed together.",
                "Supported and inconclusive claims for the same metric are never merged.",
                "Historical anomalies and peer anomalies are never merged as one evidence item.",
                "Mid-2 D/E and CCAI D/E remain definition-incompatible.",
                "Compaction never upgrades evidence quality.",
                "Conflict themes preserve opposing findings without causation claims.",
                "All verification limitations are retained with finding-id traceability "
                "where applicable; UI must not truncate them.",
                "Groups expose reporting_period plus periods_involved; mixed fiscal "
                "periods are preserved.",
            ],
        },
    }
