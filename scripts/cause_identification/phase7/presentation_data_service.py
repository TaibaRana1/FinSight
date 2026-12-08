"""Read-only assembly of Phase 1–6 frozen outputs for Phase 7 presentation."""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path
from typing import Any

from .paths import (
    APPROVED_TRACKS,
    COMPANY_NAMES,
    PHASE1_DERIVED,
    PHASE2_DERIVED,
    PHASE5_DERIVED,
    PHASE6_DERIVED,
    WAVE2_BATCH1_ROOT,
    active_presentation_tracks,
    wave2_batch1_artefacts_available,
)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class PresentationDataService:
    """In-memory index over frozen Cause Identification artefacts."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loaded = False
        self.explanations: list[dict[str, Any]] = []
        self.interpretations: list[dict[str, Any]] = []
        self.contributions: list[dict[str, Any]] = []
        self.relationships: list[dict[str, Any]] = []
        self.evidence: list[dict[str, Any]] = []
        self.phase2_by_key: dict[tuple, dict[str, Any]] = {}
        self.phase1_by_key: dict[tuple, dict[str, Any]] = {}
        self.phase5_summary: dict[str, Any] = {}
        self.phase6_summary: dict[str, Any] = {}
        self.wave2_batch1_loaded: bool = False

    def ensure_loaded(self) -> None:
        with self._lock:
            if self._loaded:
                return
            self._load()
            self._loaded = True

    def _index_phase2(self, records: list[dict[str, Any]]) -> None:
        for r in records:
            metric = r.get("canonical_metric") or r.get("metric")
            key = (
                r["company_id"],
                r["reporting_basis"],
                int(r["financial_year"]),
                metric,
            )
            self.phase2_by_key[key] = r

    def _index_phase1(self, records: list[dict[str, Any]]) -> None:
        for r in records:
            metric = r.get("canonical_metric") or r.get("metric_name")
            key = (
                r["company_id"],
                r["reporting_basis"],
                int(r["financial_year"]),
                metric,
            )
            self.phase1_by_key[key] = r

    def _load(self) -> None:
        self.explanations = _load_json(PHASE5_DERIVED / "explanations.json")["explanations"]
        self.interpretations = _load_json(PHASE6_DERIVED / "interpretations.json")[
            "interpretations"
        ]
        self.contributions = _load_csv(PHASE5_DERIVED / "explanation_contributions.csv")
        self.relationships = _load_csv(PHASE5_DERIVED / "explanation_relationships.csv")
        self.evidence = _load_csv(PHASE5_DERIVED / "explanation_evidence.csv")
        self.phase5_summary = _load_json(PHASE5_DERIVED / "summary.json")
        self.phase6_summary = _load_json(PHASE6_DERIVED / "summary.json")

        self._index_phase2(_load_json(PHASE2_DERIVED / "anomaly_results.json")["records"])
        self._index_phase1(
            _load_json(PHASE1_DERIVED / "financial_change_results.json")["changes"]
        )

        # Additive Wave 2 Batch 1 overlay — never overwrites Tier A rows for same key.
        if wave2_batch1_artefacts_available():
            w2_p5 = WAVE2_BATCH1_ROOT / "phase5"
            w2_p6 = WAVE2_BATCH1_ROOT / "phase6"
            w2_p2 = WAVE2_BATCH1_ROOT / "phase2"
            w2_p1 = WAVE2_BATCH1_ROOT / "phase1"
            self.explanations.extend(_load_json(w2_p5 / "explanations.json")["explanations"])
            self.interpretations.extend(
                _load_json(w2_p6 / "interpretations.json")["interpretations"]
            )
            self.contributions.extend(
                _load_csv(w2_p5 / "explanation_contributions.csv")
            )
            self.relationships.extend(
                _load_csv(w2_p5 / "explanation_relationships.csv")
            )
            self.evidence.extend(_load_csv(w2_p5 / "explanation_evidence.csv"))
            self._index_phase2(_load_json(w2_p2 / "anomaly_results.json")["records"])
            self._index_phase1(
                _load_json(w2_p1 / "financial_change_results.json")["changes"]
            )
            self.wave2_batch1_loaded = True
        else:
            self.wave2_batch1_loaded = False

    def list_companies(self) -> list[dict[str, Any]]:
        self.ensure_loaded()
        out = []
        for ticker, basis in sorted(active_presentation_tracks().items()):
            rows = [e for e in self.explanations if e["ticker"] == ticker]
            imps = [i for i in self.interpretations if i["ticker"] == ticker]
            periods = sorted({int(e["financial_year"]) for e in rows})
            anomalous = sum(1 for e in rows if e["anomaly_classification"] == "ANOMALOUS")
            watch = sum(1 for e in rows if e["anomaly_classification"] == "WATCH")
            insuff = sum(
                1
                for i in imps
                if i.get("impact_category") == "INSUFFICIENT_EVIDENCE"
            )
            evidence_rows = sum(1 for ev in self.evidence if ev.get("company_id") == ticker)
            out.append(
                {
                    "ticker": ticker,
                    "company_name": COMPANY_NAMES.get(ticker, ticker),
                    "reporting_basis": basis,
                    "periods": periods,
                    "anomaly_count": len(rows),
                    "anomalous_count": anomalous,
                    "watch_count": watch,
                    "explanation_count": len(rows),
                    "interpretation_count": len(imps),
                    "insufficient_impact_count": insuff,
                    "evidence_row_count": evidence_rows,
                }
            )
        return out

    def company_overview(self, ticker: str) -> dict[str, Any] | None:
        ticker = ticker.upper()
        companies = {c["ticker"]: c for c in self.list_companies()}
        base = companies.get(ticker)
        if not base:
            return None
        rows = [e for e in self.explanations if e["ticker"] == ticker]
        period_stats = []
        for fy in base["periods"]:
            fy_rows = [e for e in rows if int(e["financial_year"]) == fy]
            fy_imps = [
                i
                for i in self.interpretations
                if i["ticker"] == ticker and int(i["financial_year"]) == fy
            ]
            period_stats.append(
                {
                    "financial_year": fy,
                    "anomaly_count": len(fy_rows),
                    "anomalous_count": sum(
                        1 for e in fy_rows if e["anomaly_classification"] == "ANOMALOUS"
                    ),
                    "watch_count": sum(
                        1 for e in fy_rows if e["anomaly_classification"] == "WATCH"
                    ),
                    "interpretation_count": len(fy_imps),
                    "impact_categories": sorted(
                        {i["impact_category"] for i in fy_imps}
                    ),
                }
            )
        return {**base, "periods_detail": period_stats}

    def list_anomalies(
        self,
        *,
        ticker: str | None = None,
        financial_year: int | None = None,
        metric: str | None = None,
        classification: str | None = None,
        impact_category: str | None = None,
    ) -> list[dict[str, Any]]:
        self.ensure_loaded()
        imps_by_exp: dict[str, list[dict[str, Any]]] = {}
        for i in self.interpretations:
            imps_by_exp.setdefault(i["explanation_id"], []).append(i)

        out = []
        for e in self.explanations:
            if ticker and e["ticker"].upper() != ticker.upper():
                continue
            if financial_year is not None and int(e["financial_year"]) != int(financial_year):
                continue
            if metric and e["target_metric"] != metric:
                continue
            if classification and e["anomaly_classification"] != classification.upper():
                continue
            linked = imps_by_exp.get(e["explanation_id"], [])
            cats = sorted({i["impact_category"] for i in linked})
            if impact_category and impact_category not in cats:
                continue
            out.append(self._anomaly_card(e, linked))
        out.sort(
            key=lambda r: (
                r["ticker"],
                int(r["financial_year"]),
                r["target_metric"],
            )
        )
        return out

    def _anomaly_card(
        self, e: dict[str, Any], linked_imps: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return {
            "explanation_id": e["explanation_id"],
            "anomaly_id": e["anomaly_id"],
            "ticker": e["ticker"],
            "company_name": COMPANY_NAMES.get(e["ticker"], e["ticker"]),
            "reporting_basis": e["reporting_basis"],
            "financial_year": e["financial_year"],
            "previous_financial_year": e.get("previous_financial_year"),
            "target_metric": e["target_metric"],
            "anomaly_classification": e["anomaly_classification"],
            "anomaly_score": e.get("anomaly_score"),
            "change_direction": e.get("change_direction"),
            "previous_value": e.get("previous_value"),
            "current_value": e.get("current_value"),
            "absolute_change": e.get("absolute_change"),
            "percentage_change": e.get("percentage_change"),
            "percentage_change_valid": e.get("percentage_change_valid"),
            "phase5_explanation_classification": e.get("explanation_classification"),
            "phase3_classification": e.get("phase3_classification"),
            "impact_categories": sorted({i["impact_category"] for i in linked_imps}),
            "impact_severities": sorted({i["impact_severity"] for i in linked_imps}),
            "currency": e.get("currency"),
            "unit": e.get("unit"),
        }

    def anomaly_detail(self, explanation_id: str) -> dict[str, Any] | None:
        self.ensure_loaded()
        e = next(
            (x for x in self.explanations if x["explanation_id"] == explanation_id),
            None,
        )
        if e is None:
            # Also allow lookup by anomaly_id
            e = next(
                (x for x in self.explanations if x["anomaly_id"] == explanation_id),
                None,
            )
        if e is None:
            return None

        eid = e["explanation_id"]
        contribs = [c for c in self.contributions if c["explanation_id"] == eid]
        rels = [r for r in self.relationships if r["explanation_id"] == eid]
        imps = [i for i in self.interpretations if i["explanation_id"] == eid]
        ev_rows = [ev for ev in self.evidence if ev["explanation_id"] == eid]

        key = (
            e["company_id"],
            e["reporting_basis"],
            int(e["financial_year"]),
            e["target_metric"],
        )
        p2 = self.phase2_by_key.get(key)
        p1 = self.phase1_by_key.get(key)

        source_refs = self._source_refs(p1, p2, e)

        return {
            "anomaly": self._anomaly_card(e, imps),
            "explanation": {
                "explanation_id": eid,
                "classification": e.get("explanation_classification"),
                "evidence_strength": e.get("evidence_strength"),
                "classification_reason": e.get("classification_reason"),
                "narrative": e.get("narrative"),
                "limitations": e.get("limitations"),
                "unresolved_questions": e.get("unresolved_questions"),
                "phase3_classification": e.get("phase3_classification"),
                "conflict_count": e.get("conflict_count"),
            },
            "contributions": [
                {
                    "contribution_id": c.get("contribution_id"),
                    "component_metric": c.get("component_metric"),
                    "signed_contribution": _num(c.get("signed_contribution")),
                    "contribution_percentage": _num(c.get("contribution_percentage")),
                    "contribution_direction": c.get("contribution_direction"),
                    "contribution_classification": c.get("contribution_classification"),
                    "accounting_identity_id": c.get("accounting_identity_id"),
                    "reconciliation_status": c.get("reconciliation_status"),
                    "reconciliation_residual": _num(c.get("reconciliation_residual")),
                    "limitation": c.get("limitation"),
                    "is_associative_only": c.get("contribution_classification")
                    == "ASSOCIATIVE_ONLY",
                    "is_direct_mathematical": c.get("contribution_classification")
                    == "DIRECT_MATHEMATICAL",
                    "is_partial_mathematical": c.get("contribution_classification")
                    == "PARTIAL_MATHEMATICAL",
                }
                for c in contribs
            ],
            "relationships": [
                {
                    "relationship_result_id": r.get("relationship_result_id"),
                    "relationship_id": r.get("relationship_id"),
                    "relationship_name": r.get("relationship_name"),
                    "target_metric": r.get("target_metric"),
                    "related_metric": r.get("related_metric"),
                    "classification": r.get("classification"),
                    "evidence_strength": r.get("evidence_strength"),
                    "directional_relationship": r.get("directional_relationship"),
                    "interpretation": r.get("interpretation"),
                    "causation_asserted": r.get("causation_asserted")
                    in (True, "True", "true"),
                    "forbidden_note_preserved": r.get("forbidden_note_preserved"),
                    "association_not_causation": True,
                }
                for r in rels
            ],
            "impacts": [
                {
                    "interpretation_id": i.get("interpretation_id"),
                    "impact_category": i.get("impact_category"),
                    "impact_severity": i.get("impact_severity"),
                    "severity_reason": i.get("severity_reason"),
                    "observed_facts": i.get("observed_facts"),
                    "historical_comparison": i.get("historical_comparison"),
                    "explanation": i.get("explanation"),
                    "evidence_completeness": i.get("evidence_completeness"),
                    "supporting_evidence_ids": i.get("supporting_evidence_ids"),
                    "limitations": i.get("limitations"),
                    "causation_asserted": bool(i.get("causation_asserted")),
                    "is_insufficient_evidence": i.get("impact_category")
                    == "INSUFFICIENT_EVIDENCE",
                }
                for i in imps
            ],
            "evidence": [
                {
                    "evidence_id": ev.get("evidence_id"),
                    "evidence_source": ev.get("evidence_source"),
                    "evidence_type": ev.get("evidence_type"),
                    "metric": ev.get("metric"),
                    "classification": ev.get("classification"),
                    "financial_year": ev.get("financial_year"),
                    "notes": ev.get("notes"),
                }
                for ev in ev_rows
            ],
            "source_references": source_refs,
            "safeguards": {
                "associative_not_direct": True,
                "association_not_causation": True,
                "no_llm_rewrite": True,
                "phase2_classification_authoritative": True,
            },
        }

    def _source_refs(
        self,
        p1: dict[str, Any] | None,
        p2: dict[str, Any] | None,
        explanation: dict[str, Any],
    ) -> list[dict[str, Any]]:
        refs: list[dict[str, Any]] = []
        src = None
        if p1 and isinstance(p1.get("source_reference"), dict):
            src = p1["source_reference"]
        elif p2:
            phase1_source = p2.get("phase1_source") or {}
            if isinstance(phase1_source.get("source_reference"), dict):
                src = phase1_source["source_reference"]
            elif phase1_source:
                src = phase1_source.get("source_reference") or phase1_source

        if isinstance(src, dict):
            for label, pdf_key, page_key, obs_key in (
                (
                    "previous",
                    "previous_source_pdf",
                    "previous_source_page",
                    "previous_observation_id",
                ),
                (
                    "current",
                    "current_source_pdf",
                    "current_source_page",
                    "current_observation_id",
                ),
            ):
                pdf = src.get(pdf_key)
                obs = src.get(obs_key)
                if not pdf and not obs:
                    continue
                refs.append(
                    {
                        "period_role": label,
                        "observation_id": obs,
                        "source_document": pdf,  # path from frozen record; not fabricated
                        "source_page": src.get(page_key),
                        "financial_period": (
                            explanation.get("previous_financial_year")
                            if label == "previous"
                            else explanation.get("financial_year")
                        ),
                        "metric": explanation.get("target_metric"),
                        "value_field": src.get("value_field") or "analysis_value_pkr",
                    }
                )

        # Stage B IDs even without PDF
        stage_b = explanation.get("stage_b_observation_ids") or ""
        for oid in [x for x in str(stage_b).split(",") if x]:
            if any(r.get("observation_id") == oid for r in refs):
                continue
            refs.append(
                {
                    "period_role": "observation",
                    "observation_id": oid,
                    "source_document": None,
                    "source_page": None,
                    "financial_period": explanation.get("financial_year"),
                    "metric": explanation.get("target_metric"),
                    "value_field": "analysis_value_pkr",
                }
            )
        return refs

    def coverage(self) -> dict[str, Any]:
        self.ensure_loaded()
        return {
            "companies": self.list_companies(),
            "phase5_summary": {
                k: self.phase5_summary.get(k)
                for k in (
                    "explanations_assembled",
                    "anomalous_considered",
                    "watch_considered",
                    "classification_counts",
                    "claims_generated",
                )
            },
            "phase6_summary": {
                k: self.phase6_summary.get(k)
                for k in (
                    "interpretations_generated",
                    "insufficient_evidence_cases",
                    "impact_category_counts",
                    "severity_counts",
                )
            },
            "metrics": sorted({e["target_metric"] for e in self.explanations}),
            "impact_categories": sorted(
                {i["impact_category"] for i in self.interpretations}
            ),
            "periods": sorted({int(e["financial_year"]) for e in self.explanations}),
        }

    def health(self) -> dict[str, Any]:
        self.ensure_loaded()
        tracks = active_presentation_tracks()
        return {
            "ok": True,
            "phase": "cause_identification_phase7",
            "feature": "Automatic Identification of Anomaly Causes",
            "lane": "cause_identification",
            "distinct_from_ccai": True,
            "companies": len(tracks),
            "tier_a_companies": len(APPROVED_TRACKS),
            "wave2_batch1_loaded": bool(getattr(self, "wave2_batch1_loaded", False)),
            "explanations": len(self.explanations),
            "interpretations": len(self.interpretations),
            "read_only": True,
        }


def _num(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


_SERVICE: PresentationDataService | None = None


def get_service() -> PresentationDataService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = PresentationDataService()
    return _SERVICE


def reset_service() -> None:
    """Drop cached presentation index (tests / Wave 2 reload)."""
    global _SERVICE
    _SERVICE = None
