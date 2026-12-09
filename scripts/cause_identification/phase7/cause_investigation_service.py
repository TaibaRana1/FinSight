"""Live cause investigation enrichment on top of frozen Phase 1–6 artefacts.

Does not re-run Temporal / CCAI detectors. Builds evidence-grounded possible
reasons from Phase 1 peer metrics, Phase 3 contributions, Phase 4 relationships,
source PDF snippets (when files exist), and optional LLM phrasing that may only
restate provided facts.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

from .presentation_data_service import PresentationDataService, get_service
from .paths import COMPANY_NAMES

logger = logging.getLogger(__name__)

_REPO = Path(__file__).resolve().parents[3]
_NEWS_DIR = _REPO / "FinSight Final iteration" / "data" / "sources" / "news"

# Peer metrics commonly relevant when investigating statement anomalies.
PEER_METRICS: tuple[str, ...] = (
    "revenue",
    "cost_of_sales",
    "gross_profit",
    "administrative_expenses",
    "operating_profit",
    "profit_after_tax",
    "trade_receivables",
    "inventory",
    "operating_cash_flow",
    "cash_and_cash_equivalents",
    "short_term_borrowings",
    "long_term_borrowings",
    "finance_cost",
    "current_assets",
    "current_liabilities",
)

UNSUPPORTED_IN_SCHEMA: tuple[str, ...] = (
    "trade_payables",
    "operating_expenses",
    "capital_expenditure",
    "tax_expense",
)

STATUS_RANK = {
    "Supported": 4,
    "Partially Supported": 3,
    "Possible": 2,
    "Contradicted": 1,
    "Cannot Establish": 0,
    "Unresolved": 0,
}

_METRIC_LABELS = {
    "revenue": "Revenue",
    "cost_of_sales": "Cost of sales",
    "gross_profit": "Gross profit",
    "administrative_expenses": "Administrative expenses",
    "operating_profit": "Operating profit",
    "profit_after_tax": "Profit after tax",
    "trade_receivables": "Trade receivables",
    "inventory": "Inventory",
    "operating_cash_flow": "Operating cash flow",
    "cash_and_cash_equivalents": "Cash and cash equivalents",
    "short_term_borrowings": "Short-term borrowings",
    "long_term_borrowings": "Long-term borrowings",
    "finance_cost": "Finance cost",
    "current_assets": "Current assets",
    "current_liabilities": "Current liabilities",
}


def _label(metric: str | None) -> str:
    if not metric:
        return "Unknown metric"
    return _METRIC_LABELS.get(metric, str(metric).replace("_", " ").title())


def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _fmt_pkr(v: Any) -> str:
    n = _num(v)
    if n is None:
        return "n/a"
    sign = "-" if n < 0 else ""
    return f"{sign}PKR {abs(n):,.0f}"


def _fmt_pct(v: Any, valid: Any = True) -> str:
    if valid in (False, "false", "False", 0, "0"):
        return "n/a (percentage safeguard)"
    n = _num(v)
    if n is None:
        return "n/a"
    return f"{n:+.2f}%"


def _dir(rec: dict[str, Any] | None) -> str:
    if not rec:
        return "UNDEFINED"
    return str(rec.get("change_direction") or "UNDEFINED")


def _map_relationship_status(classification: str | None, strength: str | None) -> str:
    c = (classification or "").upper()
    s = (strength or "").lower()
    if "CONTRADICT" in s or c in {"UNSUPPORTED", "CONTRADICTED"}:
        return "Contradicted"
    if c in {"STRONG_ASSOCIATION"}:
        return "Supported"
    if c in {"MODERATE_ASSOCIATION", "PARTIAL", "PARTIALLY_SUPPORTED"}:
        return "Partially Supported"
    if c in {"WEAK_ASSOCIATION", "POSSIBLE", "POSSIBLE_EXPLANATION"}:
        return "Possible"
    if c in {"INSUFFICIENT", "INSUFFICIENT_EVIDENCE", "NOT_EVALUATED"}:
        return "Cannot Establish"
    return "Possible"


def _phase1_peer_changes(
    svc: PresentationDataService,
    *,
    company_id: str,
    reporting_basis: str,
    financial_year: int,
) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for metric, rec in list(svc.phase1_by_key.items()):
        cid, basis, fy, m = metric
        if cid != company_id or basis != reporting_basis or int(fy) != int(financial_year):
            continue
        out[str(m)] = rec
    return out


def _phase1_card(rec: dict[str, Any] | None, metric: str) -> dict[str, Any]:
    if not rec:
        return {
            "metric": metric,
            "label": _label(metric),
            "available": False,
            "previous_value": None,
            "current_value": None,
            "absolute_change": None,
            "percentage_change": None,
            "percentage_change_valid": False,
            "change_direction": None,
            "source_reference": None,
        }
    calc = rec.get("calculation_status")
    pct_valid = calc not in {"OK_NEGATIVE_PRIOR", "INVALID_PERCENTAGE", "NEGATIVE_PRIOR"}
    prev = _num(rec.get("previous_value"))
    if prev == 0:
        pct_valid = False
    src = rec.get("source_reference") if isinstance(rec.get("source_reference"), dict) else None
    return {
        "metric": metric,
        "label": _label(metric),
        "available": True,
        "previous_value": _num(rec.get("previous_value")),
        "current_value": _num(rec.get("current_value")),
        "absolute_change": _num(rec.get("absolute_change")),
        "percentage_change": _num(rec.get("percentage_change")),
        "percentage_change_valid": pct_valid,
        "change_direction": rec.get("change_direction"),
        "source_reference": src,
        "previous_observation_id": rec.get("previous_observation_id"),
        "current_observation_id": rec.get("current_observation_id"),
    }


def _hypothesis(
    *,
    factor_id: str,
    title: str,
    explanation: str,
    status: str,
    related_metrics: list[str],
    supporting_figures: list[dict[str, Any]],
    evidence_ids: list[str],
    evidence_refs: list[dict[str, Any]],
    support_note: str,
    contradicts: bool = False,
    is_primary_candidate: bool = True,
) -> dict[str, Any]:
    return {
        "factor_id": factor_id,
        "title": title,
        "explanation": explanation,
        "status": status,
        "related_metrics": related_metrics,
        "supporting_figures": supporting_figures,
        "evidence_ids": evidence_ids,
        "evidence_refs": evidence_refs,
        "support_note": support_note,
        "contradicts": contradicts,
        "is_primary_candidate": is_primary_candidate,
        "association_not_causation": True,
    }


def _figure_line(card: dict[str, Any]) -> dict[str, Any]:
    return {
        "metric": card["metric"],
        "label": card["label"],
        "previous_value": card.get("previous_value"),
        "current_value": card.get("current_value"),
        "absolute_change": card.get("absolute_change"),
        "percentage_change": card.get("percentage_change"),
        "percentage_change_valid": card.get("percentage_change_valid"),
        "change_direction": card.get("change_direction"),
        "display": (
            f"{card['label']}: {_fmt_pkr(card.get('previous_value'))} → "
            f"{_fmt_pkr(card.get('current_value'))} "
            f"({_fmt_pct(card.get('percentage_change'), card.get('percentage_change_valid'))})"
        ),
    }


def _refs_from_card(card: dict[str, Any]) -> list[dict[str, Any]]:
    src = card.get("source_reference") or {}
    refs: list[dict[str, Any]] = []
    if not isinstance(src, dict):
        return refs
    for role, pdf_k, page_k, obs_k in (
        ("previous", "previous_source_pdf", "previous_source_page", "previous_observation_id"),
        ("current", "current_source_pdf", "current_source_page", "current_observation_id"),
    ):
        pdf = src.get(pdf_k)
        page = src.get(page_k)
        obs = src.get(obs_k) or card.get(obs_k)
        if not pdf and not obs:
            continue
        refs.append(
            {
                "period_role": role,
                "metric": card.get("metric"),
                "statement_name": "Annual report (Stage B source)",
                "source_document": pdf,
                "source_page": page,
                "observation_id": obs,
                "announcement_url": None,
            }
        )
    return refs


def _build_contribution_hypotheses(detail: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for c in detail.get("contributions") or []:
        metric = c.get("component_metric")
        klass = (c.get("contribution_classification") or "").upper()
        if klass == "DIRECT_MATHEMATICAL":
            status = "Supported"
            title = f"{_label(metric)} accounts for part of the anomaly bridge"
            note = "Direct mathematical contribution from the accounting identity."
        elif klass == "PARTIAL_MATHEMATICAL":
            status = "Partially Supported"
            title = f"{_label(metric)} partially bridges the anomaly"
            note = "Partial mathematical bridge; residual remains unexplained."
        else:
            status = "Possible"
            title = f"{_label(metric)} moved with the anomaly (associative)"
            note = "Associative contribution only — not proof of causation."
        share = c.get("contribution_percentage")
        share_txt = f"{float(share):.1f}%" if _num(share) is not None else "n/a"
        explanation = (
            f"{_label(metric)} shows a signed contribution of "
            f"{_fmt_pkr(c.get('signed_contribution'))} ({share_txt} of the bridge). "
            f"Direction: {c.get('contribution_direction') or 'n/a'}. {note}"
        )
        out.append(
            _hypothesis(
                factor_id=f"contrib::{metric}",
                title=title,
                explanation=explanation,
                status=status,
                related_metrics=[metric] if metric else [],
                supporting_figures=[
                    {
                        "metric": metric,
                        "label": _label(metric),
                        "display": (
                            f"Signed contribution {_fmt_pkr(c.get('signed_contribution'))}; "
                            f"share {share_txt}"
                        ),
                        "signed_contribution": c.get("signed_contribution"),
                        "contribution_percentage": c.get("contribution_percentage"),
                    }
                ],
                evidence_ids=[c.get("contribution_id")] if c.get("contribution_id") else [],
                evidence_refs=[],
                support_note=note,
            )
        )
    return out


def _build_relationship_hypotheses(
    detail: dict[str, Any], peers: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in detail.get("relationships") or []:
        status = _map_relationship_status(r.get("classification"), r.get("evidence_strength"))
        related = r.get("related_metric")
        target = r.get("target_metric")
        # For display, prefer the non-anomaly peer metric as the "factor" metric.
        anomaly_metric = (detail.get("anomaly") or {}).get("target_metric")
        factor_metric = related if related != anomaly_metric else target
        if factor_metric == anomaly_metric:
            factor_metric = related or target
        card = _phase1_card(peers.get(str(factor_metric)), str(factor_metric or "related"))
        figures = [_figure_line(card)] if card.get("available") else []
        anomaly_card = _phase1_card(
            peers.get(str(anomaly_metric)), str(anomaly_metric or "anomaly")
        )
        if anomaly_card.get("available"):
            figures.insert(0, _figure_line(anomaly_card))
        title = r.get("relationship_name") or f"{_label(factor_metric)} vs anomaly"
        interpretation = r.get("interpretation") or (
            "Cross-statement association evaluated; causation is not asserted."
        )
        if status == "Contradicted":
            explanation = (
                f"{interpretation} The stored Phase 4 result classifies this pattern as "
                f"{r.get('classification')} (strength: {r.get('evidence_strength')}). "
                "This factor does not explain the anomaly under the expected relationship test."
            )
        elif status in {"Supported", "Partially Supported", "Possible"}:
            explanation = (
                f"{interpretation} Supporting figures are taken from Phase 1 change records "
                "for the same company, basis, and year."
            )
        else:
            explanation = (
                f"{interpretation} Available evidence is insufficient to establish this relationship."
            )
        eids = []
        if r.get("relationship_result_id"):
            eids.append(r["relationship_result_id"])
        out.append(
            _hypothesis(
                factor_id=f"rel::{r.get('relationship_id') or factor_metric}",
                title=title,
                explanation=explanation,
                status=status,
                related_metrics=[m for m in [factor_metric, anomaly_metric] if m],
                supporting_figures=figures,
                evidence_ids=eids,
                evidence_refs=_refs_from_card(card) + _refs_from_card(anomaly_card),
                support_note=(
                    "Phase 4 cross-statement relationship. Association is not causation."
                ),
                contradicts=status == "Contradicted",
                is_primary_candidate=status
                in {"Supported", "Partially Supported", "Possible"},
            )
        )
    return out


def _build_context_hypotheses(
    detail: dict[str, Any], peers: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Additional possible reasons from peer metric co-movement (not a Phase 4 hit)."""
    anomaly = detail.get("anomaly") or {}
    metric = anomaly.get("target_metric")
    a_dir = str(anomaly.get("change_direction") or _dir(peers.get(str(metric))))
    out: list[dict[str, Any]] = []
    covered = set()
    for r in detail.get("relationships") or []:
        covered.add(r.get("related_metric"))
        covered.add(r.get("target_metric"))

    # Profitability alignment for cash-flow anomalies
    if metric == "operating_cash_flow":
        for peer in ("operating_profit", "profit_after_tax", "revenue"):
            if peer in covered:
                # Still add alignment narrative if Phase4 only tested divergence
                pass
            card = _phase1_card(peers.get(peer), peer)
            if not card.get("available"):
                continue
            p_dir = str(card.get("change_direction") or "UNDEFINED")
            a_card = _phase1_card(peers.get("operating_cash_flow"), "operating_cash_flow")
            if a_dir in {"INCREASE", "DECREASE"} and p_dir == a_dir:
                title = (
                    f"Higher {_label(peer).lower()} moved in the same direction as operating cash flow"
                    if a_dir == "INCREASE"
                    else f"Lower {_label(peer).lower()} moved with operating cash flow"
                )
                explanation = (
                    f"{_label(peer)} {_fmt_pct(card.get('percentage_change'), card.get('percentage_change_valid'))} "
                    f"while operating cash flow "
                    f"{_fmt_pct(a_card.get('percentage_change'), a_card.get('percentage_change_valid'))}. "
                    "Directional alignment is consistent with earnings contributing to cash generation, "
                    "but without a complete cash-flow reconciliation this remains a possible explanation, "
                    "not a confirmed cause."
                )
                out.append(
                    _hypothesis(
                        factor_id=f"ctx::align::{peer}",
                        title=title,
                        explanation=explanation,
                        status="Partially Supported",
                        related_metrics=[peer, "operating_cash_flow"],
                        supporting_figures=[_figure_line(a_card), _figure_line(card)],
                        evidence_ids=[
                            x
                            for x in [
                                a_card.get("current_observation_id"),
                                card.get("current_observation_id"),
                            ]
                            if x
                        ],
                        evidence_refs=_refs_from_card(a_card) + _refs_from_card(card),
                        support_note="Directional alignment from Phase 1 changes; not a cash-flow bridge.",
                    )
                )
            elif a_dir in {"INCREASE", "DECREASE"} and p_dir in {"INCREASE", "DECREASE"} and p_dir != a_dir:
                out.append(
                    _hypothesis(
                        factor_id=f"ctx::diverge::{peer}",
                        title=f"{_label(peer)} moved opposite to operating cash flow",
                        explanation=(
                            f"{_label(peer)} and operating cash flow moved in opposite directions. "
                            "This may indicate working-capital or non-cash items intervening, "
                            "but it does not by itself prove the cause of the cash-flow anomaly."
                        ),
                        status="Possible",
                        related_metrics=[peer, "operating_cash_flow"],
                        supporting_figures=[_figure_line(a_card), _figure_line(card)],
                        evidence_ids=[],
                        evidence_refs=_refs_from_card(a_card) + _refs_from_card(card),
                        support_note="Opposite direction observed in Phase 1; association only.",
                    )
                )

        # WC collection / inventory hypotheses (explicit support or contradict)
        for peer, label_good, label_bad in (
            (
                "trade_receivables",
                "Improved customer collections (receivables fell while cash flow rose)",
                "Receivables rose with cash flow — classic collection-pressure pattern not met",
            ),
            (
                "inventory",
                "Lower inventory investment freed operating cash",
                "Inventory rose with cash flow — inventory-drain pattern not met",
            ),
        ):
            card = _phase1_card(peers.get(peer), peer)
            if not card.get("available"):
                out.append(
                    _hypothesis(
                        factor_id=f"ctx::missing::{peer}",
                        title=f"{_label(peer)} unavailable for this period",
                        explanation=(
                            f"{_label(peer)} is not present in Phase 1 for this company/period, "
                            "so this working-capital explanation cannot be established."
                        ),
                        status="Cannot Establish",
                        related_metrics=[peer],
                        supporting_figures=[],
                        evidence_ids=[],
                        evidence_refs=[],
                        support_note="Missing peer metric in Stage B / Phase 1.",
                        is_primary_candidate=False,
                    )
                )
                continue
            a_card = _phase1_card(peers.get("operating_cash_flow"), "operating_cash_flow")
            p_dir = str(card.get("change_direction") or "UNDEFINED")
            # Support: AR/Inv down + OCF up, or AR/Inv up + OCF down
            supportive = (
                (a_dir == "INCREASE" and p_dir == "DECREASE")
                or (a_dir == "DECREASE" and p_dir == "INCREASE")
            )
            same = a_dir in {"INCREASE", "DECREASE"} and p_dir == a_dir
            if supportive:
                out.append(
                    _hypothesis(
                        factor_id=f"ctx::wc::{peer}",
                        title=label_good,
                        explanation=(
                            f"{_label(peer)} {_fmt_pct(card.get('percentage_change'), card.get('percentage_change_valid'))} "
                            f"while operating cash flow "
                            f"{_fmt_pct(a_card.get('percentage_change'), a_card.get('percentage_change_valid'))}. "
                            "This inverse working-capital pattern is consistent with a possible cash-timing "
                            "explanation. It is not a complete cash-flow reconciliation."
                        ),
                        status="Partially Supported",
                        related_metrics=[peer, "operating_cash_flow"],
                        supporting_figures=[_figure_line(a_card), _figure_line(card)],
                        evidence_ids=[],
                        evidence_refs=_refs_from_card(a_card) + _refs_from_card(card),
                        support_note="Inverse WC pattern from Phase 1 directions.",
                    )
                )
            elif same:
                out.append(
                    _hypothesis(
                        factor_id=f"ctx::wc::{peer}",
                        title=label_bad,
                        explanation=(
                            f"{_label(peer)} and operating cash flow both moved {a_dir.lower()}. "
                            "The expected inverse working-capital pattern is not observed, so this "
                            "factor does not explain the anomaly under that test."
                        ),
                        status="Contradicted",
                        related_metrics=[peer, "operating_cash_flow"],
                        supporting_figures=[_figure_line(a_card), _figure_line(card)],
                        evidence_ids=[],
                        evidence_refs=_refs_from_card(a_card) + _refs_from_card(card),
                        support_note="Same-direction WC movement contradicts inverse-WC hypothesis.",
                        contradicts=True,
                        is_primary_candidate=False,
                    )
                )

    # Gross-profit / margin style context
    if metric in {"gross_profit", "operating_profit", "profit_after_tax", "revenue"}:
        for peer in ("revenue", "cost_of_sales", "gross_profit", "administrative_expenses"):
            if peer == metric or peer in covered:
                continue
            card = _phase1_card(peers.get(peer), peer)
            if not card.get("available"):
                continue
            a_card = _phase1_card(peers.get(str(metric)), str(metric))
            out.append(
                _hypothesis(
                    factor_id=f"ctx::pl::{peer}",
                    title=f"{_label(peer)} change in the same reporting period",
                    explanation=(
                        f"{_label(peer)} moved "
                        f"{_fmt_pct(card.get('percentage_change'), card.get('percentage_change_valid'))} "
                        f"in FY{anomaly.get('financial_year')} while {_label(metric)} moved "
                        f"{_fmt_pct(a_card.get('percentage_change'), a_card.get('percentage_change_valid'))}. "
                        "Treat this as contextual co-movement unless a Phase 3 identity links them."
                    ),
                    status="Possible",
                    related_metrics=[peer, str(metric)],
                    supporting_figures=[_figure_line(a_card), _figure_line(card)],
                    evidence_ids=[],
                    evidence_refs=_refs_from_card(card),
                    support_note="Peer P&L context from Phase 1.",
                )
            )

    return out


def _pdf_snippets(refs: list[dict[str, Any]], *, limit: int = 4) -> list[dict[str, Any]]:
    snippets: list[dict[str, Any]] = []
    try:
        if str(_REPO / "scripts") not in sys.path:
            sys.path.insert(0, str(_REPO / "scripts"))
        from phase15.unit_evidence import load_page_text  # type: ignore
    except Exception:  # noqa: BLE001
        return snippets

    seen: set[tuple[str, int]] = set()
    for ref in refs:
        pdf = ref.get("source_document")
        page = ref.get("source_page")
        if not pdf or page is None:
            continue
        try:
            page_i = int(page)
        except (TypeError, ValueError):
            continue
        key = (str(pdf), page_i)
        if key in seen:
            continue
        seen.add(key)
        text = load_page_text(str(pdf).replace("\\", "/"), page_i) or ""
        excerpt = re.sub(r"\s+", " ", text).strip()[:500]
        snippets.append(
            {
                "source_document": pdf,
                "source_page": page_i,
                "metric": ref.get("metric"),
                "period_role": ref.get("period_role"),
                "excerpt_available": bool(excerpt),
                "excerpt": excerpt or None,
                "note": (
                    "Statement-page text excerpt for verification only; "
                    "not treated as a management explanation."
                    if excerpt
                    else "PDF page could not be read on this machine."
                ),
            }
        )
        if len(snippets) >= limit:
            break
    return snippets


def _load_announcements(ticker: str) -> list[dict[str, Any]]:
    path = _NEWS_DIR / f"{ticker.upper()}_announcements.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = data.get("announcements") or data.get("items") or []
    else:
        rows = []
    out = []
    for row in rows[:20]:
        if not isinstance(row, dict):
            continue
        out.append(
            {
                "title": row.get("title") or row.get("headline"),
                "date": row.get("date") or row.get("published_at"),
                "url": row.get("url") or row.get("link"),
                "summary": row.get("summary") or row.get("text"),
                "source": "psx_or_news_store",
            }
        )
    return out


def _select_primary(factors: list[dict[str, Any]]) -> dict[str, Any] | None:
    candidates = [f for f in factors if f.get("is_primary_candidate")]
    pool = candidates or factors
    if not pool:
        return None
    pool_sorted = sorted(
        pool,
        key=lambda f: (
            STATUS_RANK.get(str(f.get("status")), 0),
            0 if f.get("contradicts") else 1,
        ),
        reverse=True,
    )
    top = pool_sorted[0]
    if STATUS_RANK.get(str(top.get("status")), 0) <= 0 or top.get("contradicts"):
        return None
    return top


def _llm_explain(payload: dict[str, Any]) -> dict[str, Any]:
    """Optional Groq rewrite. Never invents figures or sources."""
    result = {
        "used": False,
        "available": False,
        "mode": "template",
        "primary_reason_text": None,
        "explanation_text": None,
        "error": None,
    }
    try:
        rg = _REPO / "FinSight Final iteration" / "report_generation"
        if str(rg) not in sys.path:
            sys.path.insert(0, str(rg))
        from llm_client import complete, llm_available, model_name  # type: ignore
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"LLM client unavailable: {exc}"
        return result

    result["available"] = bool(llm_available())
    if not result["available"]:
        result["error"] = "GROQ_API_KEY not configured or groq package missing"
        return result

    primary = payload.get("primary_possible_reason")
    factors = payload.get("possible_causes") or []
    anomaly = payload.get("anomaly") or {}
    compact = {
        "anomaly": {
            "company": anomaly.get("ticker"),
            "metric": anomaly.get("target_metric"),
            "year": anomaly.get("financial_year"),
            "previous_value": anomaly.get("previous_value"),
            "current_value": anomaly.get("current_value"),
            "percentage_change": anomaly.get("percentage_change"),
            "change_direction": anomaly.get("change_direction"),
        },
        "primary_possible_reason": primary,
        "other_factors": [
            {
                "title": f.get("title"),
                "status": f.get("status"),
                "explanation": f.get("explanation"),
                "evidence_ids": f.get("evidence_ids"),
                "supporting_figures": f.get("supporting_figures"),
            }
            for f in factors[:8]
        ],
        "evidence_gaps": payload.get("evidence_gaps") or [],
        "frozen_explanation_classification": (payload.get("explanation") or {}).get(
            "classification"
        ),
    }
    system = (
        "You are FinSight's anomaly-cause writer. Explain possible reasons for a financial "
        "anomaly using ONLY the JSON facts provided. Rules: (1) Never invent numbers, PDF pages, "
        "announcements, or causes. (2) Distinguish observed facts from possible explanations. "
        "(3) Association is not causation. (4) Cite evidence_ids when present. (5) If no supported "
        "reason exists, say so clearly and list missing evidence. "
        "Return plain text with sections: PRIMARY_REASON, EXPLANATION, EVIDENCE_STATUS, CAVEAT."
    )
    user = (
        "Write a short, clear investigation narrative for analysts.\n\n"
        + json.dumps(compact, ensure_ascii=True, default=str)
    )
    try:
        text = complete(system, user, max_tokens_override=900)
    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)
        return result

    result["used"] = True
    result["mode"] = "llm"
    result["model"] = model_name()
    result["raw_text"] = text
    # Soft parse sections (plain or markdown headings)
    primary_m = re.search(
        r"(?:\*\*)?PRIMARY_REASON(?:\*\*)?\s*:?\s*(.+?)(?=\n\s*(?:\*\*)?[A-Z_]{3,}(?:\*\*)?\s*:|\Z)",
        text,
        re.S | re.I,
    )
    expl_m = re.search(
        r"(?:\*\*)?EXPLANATION(?:\*\*)?\s*:?\s*(.+?)(?=\n\s*(?:\*\*)?[A-Z_]{3,}(?:\*\*)?\s*:|\Z)",
        text,
        re.S | re.I,
    )
    primary_txt = primary_m.group(1).strip() if primary_m else ""
    expl_txt = expl_m.group(1).strip() if expl_m else ""
    # Drop leftover markdown emphasis
    primary_txt = re.sub(r"^\*+\s*|\s*\*+$", "", primary_txt).strip()
    result["primary_reason_text"] = primary_txt or (primary or {}).get("title")
    result["explanation_text"] = expl_txt or text.strip()
    return result


def investigate(
    explanation_id: str,
    *,
    use_llm: bool = True,
    ticker: str | None = None,
    svc: PresentationDataService | None = None,
) -> dict[str, Any] | None:
    service = svc or get_service()
    detail = service.anomaly_detail(explanation_id)
    if detail is None:
        return None
    anomaly = detail["anomaly"]
    if ticker and anomaly["ticker"].upper() != ticker.upper():
        return None

    company_id = anomaly["ticker"]
    # explanations store company_id; anomaly card uses ticker
    exp_row = next(
        (
            x
            for x in service.explanations
            if x.get("explanation_id") == detail["explanation"]["explanation_id"]
        ),
        None,
    )
    if exp_row:
        company_id = exp_row.get("company_id") or anomaly["ticker"]

    peers_raw = _phase1_peer_changes(
        service,
        company_id=company_id,
        reporting_basis=anomaly["reporting_basis"],
        financial_year=int(anomaly["financial_year"]),
    )
    peer_cards = {m: _phase1_card(peers_raw.get(m), m) for m in PEER_METRICS}
    # Ensure anomaly metric present
    am = anomaly.get("target_metric")
    if am and am not in peer_cards:
        peer_cards[am] = _phase1_card(peers_raw.get(am), am)

    factors: list[dict[str, Any]] = []
    factors.extend(_build_contribution_hypotheses(detail))
    factors.extend(_build_relationship_hypotheses(detail, peers_raw))
    factors.extend(_build_context_hypotheses(detail, peers_raw))

    # Deduplicate by factor_id keeping highest status
    by_id: dict[str, dict[str, Any]] = {}
    for f in factors:
        fid = f["factor_id"]
        prev = by_id.get(fid)
        if prev is None or STATUS_RANK.get(f["status"], 0) > STATUS_RANK.get(prev["status"], 0):
            by_id[fid] = f
    factors = list(by_id.values())

    primary = _select_primary(factors)
    other = [f for f in factors if primary is None or f["factor_id"] != primary["factor_id"]]
    other.sort(key=lambda f: STATUS_RANK.get(str(f.get("status")), 0), reverse=True)

    # Evidence bundle
    evidence_refs: list[dict[str, Any]] = list(detail.get("source_references") or [])
    for f in factors:
        for ref in f.get("evidence_refs") or []:
            if ref not in evidence_refs:
                evidence_refs.append(ref)
    snippets = _pdf_snippets(evidence_refs)
    announcements = _load_announcements(anomaly["ticker"])

    gaps: list[str] = []
    ex = detail.get("explanation") or {}
    if ex.get("classification") in {"UNRESOLVED", "INSUFFICIENT_EVIDENCE"}:
        gaps.append(
            f"Frozen Phase 5 explanation classification is {ex.get('classification')}: "
            "no complete accounting identity attributes the anomaly to components."
        )
    if ex.get("limitations"):
        gaps.append(str(ex["limitations"]))
    if ex.get("unresolved_questions"):
        gaps.append(f"Unresolved: {ex['unresolved_questions']}")
    for name in UNSUPPORTED_IN_SCHEMA:
        gaps.append(
            f"{_label(name)} is not in the Stage B standardized schema for Cause Identification, "
            "so it cannot be investigated quantitatively here."
        )
    for m in PEER_METRICS:
        if m == am:
            continue
        if not peer_cards.get(m, {}).get("available"):
            # only note high-value missing peers briefly
            if m in {"trade_receivables", "inventory", "revenue", "operating_profit", "profit_after_tax"}:
                gaps.append(
                    f"{_label(m)} change is unavailable for {anomaly['ticker']} "
                    f"FY{anomaly['financial_year']} ({anomaly['reporting_basis']})."
                )
    if not announcements:
        gaps.append(
            f"No PSX/news announcement file is available for {anomaly['ticker']} "
            f"(expected under FinSight Final iteration/data/sources/news/)."
        )
    if primary is None:
        gaps.append(
            "No evidence-supported primary reason could be established from contributions, "
            "cross-statement relationships, or peer-metric patterns."
        )

    if primary is None:
        primary_block = {
            "title": "No evidence-supported reason established",
            "explanation": (
                "Available Phase 1–4 evidence does not support a clear explanation for why this "
                "anomaly occurred. Contradicted working-capital or divergence tests are retained "
                "below. Do not treat the absence of a reason as proof that none exists — required "
                "disclosures or cash-flow note detail may be missing from the current dataset."
            ),
            "status": "Unresolved",
            "supporting_figures": [
                {
                    "metric": am,
                    "label": _label(am),
                    "display": (
                        f"{_label(am)}: {_fmt_pkr(anomaly.get('previous_value'))} → "
                        f"{_fmt_pkr(anomaly.get('current_value'))} "
                        f"({_fmt_pct(anomaly.get('percentage_change'), anomaly.get('percentage_change_valid'))})"
                    ),
                }
            ],
            "evidence_ids": [e.get("evidence_id") for e in (detail.get("evidence") or []) if e.get("evidence_id")],
            "evidence_refs": detail.get("source_references") or [],
            "association_not_causation": True,
        }
    else:
        primary_block = {
            "title": primary["title"],
            "explanation": primary["explanation"],
            "status": primary["status"],
            "supporting_figures": primary.get("supporting_figures") or [],
            "evidence_ids": primary.get("evidence_ids") or [],
            "evidence_refs": primary.get("evidence_refs") or [],
            "support_note": primary.get("support_note"),
            "factor_id": primary.get("factor_id"),
            "association_not_causation": True,
        }

    payload = {
        **detail,
        "investigation": {
            "version": "cause_investigation_v1",
            "company_name": COMPANY_NAMES.get(anomaly["ticker"], anomaly["ticker"]),
            "peer_metric_changes": [peer_cards[m] for m in PEER_METRICS if m in peer_cards],
            "unsupported_schema_metrics": list(UNSUPPORTED_IN_SCHEMA),
            "pdf_snippets": snippets,
            "announcements": announcements,
            "announcements_available": bool(announcements),
        },
        "primary_possible_reason": primary_block,
        "possible_causes": other,
        "evidence_gaps": gaps,
        "what_happened": {
            "summary": (
                f"{anomaly.get('ticker')} {_label(am)} "
                f"{str(anomaly.get('change_direction') or 'changed').lower()} "
                f"from {_fmt_pkr(anomaly.get('previous_value'))} to "
                f"{_fmt_pkr(anomaly.get('current_value'))} "
                f"({_fmt_pct(anomaly.get('percentage_change'), anomaly.get('percentage_change_valid'))}) "
                f"in FY{anomaly.get('financial_year')}."
            ),
            "detection_source": "Temporal Anomaly Intelligence",
        },
        "safeguards": {
            **(detail.get("safeguards") or {}),
            "association_not_causation": True,
            "llm_may_rephrase_only": True,
            "no_fabricated_causes": True,
            "no_llm_rewrite": False,
        },
    }

    if use_llm:
        payload["llm_writer"] = _llm_explain(payload)
        lw = payload["llm_writer"]
        if lw.get("used"):
            if lw.get("primary_reason_text"):
                payload["primary_possible_reason"]["llm_title"] = lw["primary_reason_text"]
            if lw.get("explanation_text"):
                payload["primary_possible_reason"]["llm_explanation"] = lw["explanation_text"]
    else:
        payload["llm_writer"] = {"used": False, "available": False, "mode": "template"}

    return payload
