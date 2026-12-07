"""CCAI Phase 14 peer-anomaly adapter → FindingEnvelope (Milestone 3).

Reads frozen Phase 14 peer_anomaly_results.csv via CCAI loaders.
Does not recompute peer statistics or rerun research phases.
Only is_anomaly=yes rows become peer_anomaly findings.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from platform_kernel.finding_envelope import EvidenceReference, FindingEnvelope
from platform_kernel.identity import require_company
from platform_kernel.validation import KernelValidationError, validate_finding

REPO_ROOT = Path(__file__).resolve().parents[3]

# Namespaced metric IDs — peer D/E must NOT equal Mid-2 TotalLiabilities/Equity.
CCAI_METRIC_IDS: dict[str, str] = {
    "gross_profit_margin": "ccai_peer_gross_profit_margin",
    "operating_profit_margin": "ccai_peer_operating_profit_margin",
    "net_profit_margin": "ccai_peer_net_profit_margin",
    "current_ratio": "ccai_peer_current_ratio",
    "quick_ratio": "ccai_peer_quick_ratio",
    "debt_to_equity": "peer_debt_to_equity_interest_bearing_or_fallback",
    "asset_turnover": "ccai_peer_asset_turnover",
    "operating_cash_flow_to_net_profit": "ccai_peer_operating_cash_flow_to_net_profit",
}

METRIC_DEFINITIONS: dict[str, str] = {
    "gross_profit_margin": "gross_profit / revenue (CCAI peer panel)",
    "operating_profit_margin": "operating_profit / revenue (CCAI peer panel)",
    "net_profit_margin": "profit_after_tax / revenue (CCAI peer panel)",
    "current_ratio": "current_assets / current_liabilities (CCAI peer panel)",
    "quick_ratio": "(current_assets - inventory) / current_liabilities (CCAI peer panel)",
    "debt_to_equity": (
        "Prefer (long_term_borrowings + short_term_borrowings) / equity; "
        "fallback total_liabilities / equity when borrowings absent. "
        "NOT equivalent to Mid-2 Trust DebtToEquity (TotalLiabilities/Equity)."
    ),
    "asset_turnover": "revenue / total_assets (CCAI peer panel)",
    "operating_cash_flow_to_net_profit": (
        "operating_cash_flow / profit_after_tax (CCAI peer panel)"
    ),
}

COMMON_LIMITATIONS = (
    "CCAI peer findings are precomputed/frozen investigative signals — not live recomputation.",
    "Peer-relative unusualness is not fraud, misstatement, or confirmed misconduct.",
    "Do not equate CCAI peer debt-to-equity with Mid-2 TotalLiabilities/Equity Trust metric.",
    "Reporting-basis harmonization may group separate vs unconsolidated as standalone.",
    "Phase 17 experimental overlays are excluded from this canonical adapter.",
)

TIER_A_CCAI = frozenset(
    {"FCCL", "KML", "KOHC", "KTML", "MLCF", "NCL", "NML", "SFL"}
)


def _phase14_path() -> Path:
    from ccai.paths import PHASE14_PEER_RESULTS

    return Path(PHASE14_PEER_RESULTS)


def ccai_artefacts_available() -> bool:
    try:
        return _phase14_path().is_file()
    except Exception:
        return False


def missing_artefacts() -> list[str]:
    path = REPO_ROOT / "data" / "processed" / "phase14" / "peer_anomaly_results.csv"
    if path.is_file():
        return []
    return ["data/processed/phase14/peer_anomaly_results.csv"]


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _split_ids(raw: str | None) -> list[str]:
    if not raw or not str(raw).strip():
        return []
    parts = [p.strip() for p in str(raw).replace("|", ";").split(";")]
    return [p for p in parts if p]


def _metric_id(panel_name: str | None) -> str | None:
    if not panel_name:
        return None
    return CCAI_METRIC_IDS.get(panel_name, f"ccai_peer_{panel_name}")


def _load_phase14_anomaly_rows() -> list[dict[str, str]]:
    from ccai.source_loader import cached_csv, parse_yes_no

    rows = cached_csv(str(_phase14_path().resolve()))
    return [r for r in rows if parse_yes_no(r.get("is_anomaly")) is True]


def _map_row(
    row: dict[str, str],
    *,
    analysis_run_id: str,
    created_at: str,
) -> FindingEnvelope:
    ticker = (row.get("company_id") or "").strip().upper()
    if not ticker:
        raise KernelValidationError("Phase 14 anomaly missing company_id")
    company = require_company(ticker)
    panel_metric = (row.get("financial_metric") or "").strip() or None
    metric_id = _metric_id(panel_metric)
    fy = row.get("financial_year")
    try:
        period = f"FY{int(fy)}" if fy not in (None, "") else None
    except (TypeError, ValueError):
        period = f"FY{fy}" if fy else None

    observed = _num(row.get("observed_value"))
    peer_median = _num(row.get("peer_group_median"))
    peer_size = _num(row.get("peer_group_size"))
    peer_size_i = int(peer_size) if peer_size is not None else None
    oids = _split_ids(row.get("source_observation_ids"))
    pdf_paths = _split_ids(row.get("source_pdf_relative_paths"))
    pdf_pages = _split_ids(row.get("source_pdf_page_numbers"))
    peer_ids = _split_ids(row.get("peer_company_ids"))
    methods = _split_ids(row.get("methods_flagged"))
    anomaly_id = (row.get("anomaly_id") or "").strip()
    if not anomaly_id:
        raise KernelValidationError("Phase 14 anomaly missing anomaly_id")

    evidence: list[EvidenceReference] = []
    for oid in oids:
        evidence.append(
            EvidenceReference(
                evidence_id=oid,
                kind="stage_b_observation",
                source="data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv",
                period=period,
            )
        )
    # PDF refs only when paths exist — never invent pages without a path.
    for i, pdf in enumerate(pdf_paths):
        page = None
        if i < len(pdf_pages):
            try:
                page = int(float(pdf_pages[i]))
            except (TypeError, ValueError):
                page = None
        evidence.append(
            EvidenceReference(
                evidence_id=f"{anomaly_id}::pdf::{i}",
                kind="source_pdf",
                source=pdf.replace("\\", "/"),
                pdf_page=page,
                period=period,
            )
        )
    evidence.append(
        EvidenceReference(
            evidence_id=anomaly_id,
            kind="phase14_peer_anomaly_row",
            source="data/processed/phase14/peer_anomaly_results.csv",
            period=period,
            note=row.get("peer_group_id"),
        )
    )

    small_peer = peer_size_i is not None and peer_size_i < 3
    evidence_available = bool(oids)
    limitations = list(COMMON_LIMITATIONS)
    if panel_metric == "debt_to_equity":
        limitations.append(METRIC_DEFINITIONS["debt_to_equity"])
    if not evidence_available:
        limitations.append(
            "Source observation IDs are absent for this Phase 14 row "
            "(common for standalone peer anomalies); evidence_available=false."
        )
    if small_peer:
        limitations.append(
            f"Small peer group (n={peer_size_i}) elevates false-positive risk."
        )
    if row.get("reporting_basis"):
        limitations.append(
            f"Reporting basis on row: {row.get('reporting_basis')}. "
            "Peer grouping may harmonize separate/unconsolidated as standalone."
        )

    explanation = (row.get("explanation") or "").strip()
    direction = row.get("anomaly_direction") or ""
    title = (
        f"Peer anomaly: {panel_metric or 'metric'} ({period or 'n/a'})"
        + (f" — {direction}" if direction else "")
    )
    description = explanation or (
        f"Phase 14 peer-relative anomaly for {ticker} {panel_metric} in {period}. "
        "Investigative statistical unusualness versus leave-one-out peers — not fraud."
    )

    extras: dict[str, Any] = {
        "anomaly_id": anomaly_id,
        "corpus": "phase14_peer",
        "precomputed": True,
        "frozen_research": True,
        "panel_metric": panel_metric,
        "metric_definition": METRIC_DEFINITIONS.get(panel_metric or ""),
        "peer_group_id": row.get("peer_group_id") or None,
        "peer_company_ids": peer_ids,
        "peer_group_size": peer_size_i,
        "peer_group_mean": _num(row.get("peer_group_mean")),
        "peer_group_median": peer_median,
        "peer_group_mad": _num(row.get("peer_group_mad")),
        "peer_group_stdev": _num(row.get("peer_group_stdev")),
        "peer_group_q1": _num(row.get("peer_group_q1")),
        "peer_group_q3": _num(row.get("peer_group_q3")),
        "iqr_lower_fence": _num(row.get("iqr_lower_fence")),
        "iqr_upper_fence": _num(row.get("iqr_upper_fence")),
        "z_score": _num(row.get("z_score")),
        "modified_z_score": _num(row.get("modified_z_score")),
        "iqr_flag": row.get("iqr_flag") or None,
        "z_flag": row.get("z_flag") or None,
        "modified_z_flag": row.get("modified_z_flag") or None,
        "detection_method": row.get("detection_method") or None,
        "methods_flagged": methods,
        "method_agreement_count": _num(row.get("method_agreement_count")),
        "peer_track": row.get("peer_track") or None,
        "peer_sector": row.get("peer_sector") or None,
        "reporting_basis": row.get("reporting_basis") or None,
        "financial_year": _num(row.get("financial_year")),
        "anomaly_direction": direction or None,
        "deviation_signed": _num(row.get("deviation_signed")),
        "deviation_magnitude": _num(row.get("deviation_magnitude")),
        "evidence_available": evidence_available,
        "evidence_status": "available" if evidence_available else "unavailable",
        "small_peer_group": small_peer,
        "concept": "peer_relative_statistical_unusualness",
        "not_fraud": True,
    }
    # Drop None extras for cleanliness
    extras = {k: v for k, v in extras.items() if v is not None and v != []}

    env = FindingEnvelope(
        finding_id=f"ccai::{anomaly_id}::peer_anomaly",
        finding_type="peer_anomaly",
        source_module="ccai",
        company_id=company.company_id,
        company_name=company.display_name,
        title=title,
        description=description,
        status="unresolved",
        reporting_period=period,
        metric_id=metric_id,
        observed_value=observed,
        reference_value=peer_median,
        unit=row.get("currency") or "ratio",
        severity="watch" if small_peer else None,
        evidence_references=evidence,
        methodology=(
            "Frozen CCAI Phase 14 peer_anomaly_results.csv "
            f"(detection_method={row.get('detection_method') or 'n/a'}; "
            f"methods_flagged={','.join(methods) or 'n/a'}). "
            "Leave-one-out peer statistics copied, not recomputed."
        ),
        limitations=limitations,
        created_at=created_at,
        analysis_run_id=analysis_run_id,
        score_regime="none",
        extras=extras,
    )
    return validate_finding(env)


def adapt_ccai_peer(
    *,
    company_id: str | None = None,
    financial_year: int | None = None,
) -> dict[str, Any]:
    """Adapt Phase 14 canonical peer anomalies to FindingEnvelope list."""
    if not ccai_artefacts_available():
        raise FileNotFoundError(
            "CCAI Phase 14 artefacts missing: " + ", ".join(missing_artefacts())
        )
    if company_id:
        require_company(company_id)

    created_at = _now_iso()
    analysis_run_id = f"ccai-peer-adapter::{created_at}"
    rows = _load_phase14_anomaly_rows()
    findings: list[dict[str, Any]] = []
    seen: set[str] = set()
    skipped = 0
    for row in rows:
        ticker = (row.get("company_id") or "").strip().upper()
        if company_id and ticker != company_id.upper():
            continue
        if financial_year is not None:
            try:
                if int(row.get("financial_year") or -1) != int(financial_year):
                    continue
            except (TypeError, ValueError):
                skipped += 1
                continue
        anomaly_id = (row.get("anomaly_id") or "").strip()
        if not anomaly_id or anomaly_id in seen:
            skipped += 1
            continue
        # Only map companies registered in the platform kernel.
        try:
            require_company(ticker)
        except KeyError:
            skipped += 1
            continue
        try:
            env = _map_row(row, analysis_run_id=analysis_run_id, created_at=created_at)
            findings.append(env.to_dict())
            seen.add(anomaly_id)
        except KernelValidationError:
            skipped += 1

    return {
        "analysis_run_id": analysis_run_id,
        "findings": findings,
        "summaries": {
            "phase14_anomaly_rows_total": len(rows),
            "findings_emitted": len(findings),
            "skipped": skipped,
            "company_filter": company_id.upper() if company_id else None,
            "financial_year_filter": financial_year,
            "canonical_source": "data/processed/phase14/peer_anomaly_results.csv",
            "excluded_corpora": ["phase13_non_peer_types", "phase17_experimental"],
            "precomputed": True,
        },
        "provenance": {
            "source_module": "ccai",
            "adapter": "platform_kernel.adapters.ccai_peer",
            "canonical_source": "data/processed/phase14/peer_anomaly_results.csv",
            "filter": "is_anomaly=yes",
            "read_only": True,
            "recomputed": False,
            "live_peer_engine": False,
            "phase17_included": False,
        },
    }


def ccai_module_status_for_company(company_id: str) -> dict[str, Any]:
    """Company-scoped CCAI module execution block."""
    cid = company_id.upper()
    label = "Cross-Company Intelligence (CCAI)"
    if not ccai_artefacts_available():
        return {
            "module_id": "ccai",
            "label": label,
            "state": "integrated_not_run",
            "detail": "CCAI adapter present but Phase 14 frozen artefacts are unavailable.",
            "finding_count": 0,
        }
    company = require_company(cid)
    if not company.lanes.get("ccai"):
        return {
            "module_id": "ccai",
            "label": label,
            "state": "not_integrated",
            "detail": (
                "CCAI peer analysis is not available for this company in the "
                "Milestone 3 platform integration (outside integrated Tier A peer lane "
                "or frozen_participate_peer exclusion)."
            ),
            "finding_count": 0,
        }
    adapted = adapt_ccai_peer(company_id=cid)
    count = len(adapted["findings"])
    return {
        "module_id": "ccai",
        "label": label,
        "state": "completed_with_findings" if count else "completed_no_findings",
        "detail": (
            "Adapted from frozen CCAI Phase 14 peer_anomaly_results.csv "
            "(is_anomaly=yes only; precomputed, not live)."
        ),
        "finding_count": count,
        "analysis_run_id": adapted["analysis_run_id"],
    }
