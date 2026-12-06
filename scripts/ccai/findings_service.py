"""Read-only findings access across Phase 13 / 14 / 17 corpora (kept separate)."""

from __future__ import annotations

from .models import FindingRecord
from .paths import (
    PHASE13_EXPLANATIONS,
    PHASE13_FINDING_EVIDENCE,
    PHASE13_UNIFIED_FINDINGS,
    PHASE14_PEER_RESULTS,
    PHASE17_NEW_FINDINGS,
    PHASE18_OBSERVATION_MAPPING,
    PHASE18_REMEDIATED_FINDINGS,
)
from .source_loader import (
    cached_csv,
    empty_to_none,
    parse_optional_int,
    parse_yes_no,
)

CORPUS_PHASE13 = "phase13_unified"
CORPUS_PHASE14 = "phase14_peer"
CORPUS_PHASE17 = "phase17_experimental"


def _split_ids(raw: str | None) -> tuple[str, ...]:
    text = empty_to_none(raw)
    if not text:
        return ()
    parts = [p.strip() for p in text.replace("|", ";").split(";")]
    return tuple(p for p in parts if p)


class FindingsService:
    """Serves findings without merging corpora into a single undifferentiated list."""

    def __init__(self) -> None:
        self._explanations = {
            r["explanation_id"]: r for r in cached_csv(str(PHASE13_EXPLANATIONS.resolve()))
        }
        self._p18_oids: dict[str, tuple[str, ...]] = {}
        for row in cached_csv(str(PHASE18_OBSERVATION_MAPPING.resolve())):
            fid = empty_to_none(row.get("finding_id"))
            oid = empty_to_none(row.get("observation_id"))
            if not fid or not oid:
                continue
            self._p18_oids.setdefault(fid, ())
            if oid not in self._p18_oids[fid]:
                self._p18_oids[fid] = self._p18_oids[fid] + (oid,)

        self._p18_remediated = {
            empty_to_none(r.get("finding_id")) or r.get("anomaly_id"): r
            for r in cached_csv(str(PHASE18_REMEDIATED_FINDINGS.resolve()))
        }

        self._p13_oids: dict[str, tuple[str, ...]] = {}
        for row in cached_csv(str(PHASE13_FINDING_EVIDENCE.resolve())):
            fid = empty_to_none(row.get("source_finding_id"))
            oid = empty_to_none(row.get("source_observation_id"))
            if not fid or not oid:
                continue
            cur = self._p13_oids.get(fid, ())
            if oid not in cur:
                self._p13_oids[fid] = cur + (oid,)

        self._phase13 = self._load_phase13()
        self._phase14 = self._load_phase14()
        self._phase17 = self._load_phase17()

        self._by_key: dict[tuple[str, str], FindingRecord] = {}
        for rec in self._phase13 + self._phase14 + self._phase17:
            self._by_key[(rec.corpus, rec.finding_id)] = rec

    def _load_phase13(self) -> list[FindingRecord]:
        out: list[FindingRecord] = []
        for row in cached_csv(str(PHASE13_UNIFIED_FINDINGS.resolve())):
            eid = empty_to_none(row.get("explanation_id"))
            expl = self._explanations.get(eid or "", {})
            finding_id = row["source_finding_id"]
            oids = self._p13_oids.get(finding_id, ())
            out.append(
                FindingRecord(
                    finding_id=finding_id,
                    corpus=CORPUS_PHASE13,
                    finding_type=empty_to_none(row.get("finding_type")) or "unknown",
                    company_id=row.get("company_id") or "",
                    ticker=row.get("company_id") or "",
                    company_name=empty_to_none(row.get("company_name")),
                    financial_year=parse_optional_int(row.get("financial_year")),
                    reporting_basis=empty_to_none(row.get("reporting_basis")),
                    source_phase=empty_to_none(row.get("source_phase")),
                    detector=empty_to_none(row.get("detection_method")),
                    metric_name=empty_to_none(row.get("metric_name")),
                    severity=empty_to_none(row.get("original_severity")),
                    explanation=empty_to_none(expl.get("explanation_text")),
                    explanation_id=eid,
                    evidence_completeness=empty_to_none(row.get("evidence_completeness")),
                    evidence_available=(
                        (empty_to_none(row.get("evidence_completeness")) or "").lower()
                        == "complete"
                    )
                    or bool(oids),
                    observation_ids=oids,
                    experimental=False,
                    provenance={
                        "source_file": "data/processed/phase13/unified_findings.csv",
                        "rule_or_metric_id": empty_to_none(row.get("rule_or_metric_id")),
                        "original_status": empty_to_none(row.get("original_status")),
                        "method_agreement_count": empty_to_none(
                            row.get("method_agreement_count")
                        ),
                        "research_limitations_note": (
                            "Investigative signal only; not a fraud determination."
                        ),
                    },
                )
            )
        return out

    def _load_phase14(self) -> list[FindingRecord]:
        out: list[FindingRecord] = []
        for row in cached_csv(str(PHASE14_PEER_RESULTS.resolve())):
            if parse_yes_no(row.get("is_anomaly")) is not True:
                continue
            finding_id = row["anomaly_id"]
            oids = _split_ids(row.get("source_observation_ids"))
            out.append(
                FindingRecord(
                    finding_id=finding_id,
                    corpus=CORPUS_PHASE14,
                    finding_type="peer_relative_anomaly",
                    company_id=row.get("company_id") or "",
                    ticker=row.get("company_id") or "",
                    company_name=empty_to_none(row.get("company_name")),
                    financial_year=parse_optional_int(row.get("financial_year")),
                    reporting_basis=empty_to_none(row.get("reporting_basis")),
                    source_phase=empty_to_none(row.get("phase")) or "phase14",
                    detector=empty_to_none(row.get("detection_method")),
                    metric_name=empty_to_none(row.get("financial_metric")),
                    severity=None,
                    explanation=empty_to_none(row.get("explanation")),
                    explanation_id=None,
                    evidence_completeness="partial" if oids else "missing_observation_ids",
                    evidence_available=bool(oids),
                    observation_ids=oids,
                    experimental=False,
                    provenance={
                        "source_file": "data/processed/phase14/peer_anomaly_results.csv",
                        "peer_track": empty_to_none(row.get("peer_track")),
                        "peer_basis_key": empty_to_none(row.get("peer_basis_key")),
                        "peer_group_id": empty_to_none(row.get("peer_group_id")),
                        "method_agreement_count": empty_to_none(
                            row.get("method_agreement_count")
                        ),
                        "note": (
                            "Phase 14 expanded peer corpus; separate from Phase 13 unified."
                        ),
                        "oid_limitation": (
                            None
                            if oids
                            else "Some Phase 14 standalone rows lack finding-level OIDs "
                            "(Phase 18 did not rewrite Phase 14 CSVs)."
                        ),
                    },
                )
            )
        return out

    def _load_phase17(self) -> list[FindingRecord]:
        out: list[FindingRecord] = []
        for row in cached_csv(str(PHASE17_NEW_FINDINGS.resolve())):
            finding_id = empty_to_none(row.get("finding_id")) or row["anomaly_id"]
            oids = _split_ids(row.get("source_observation_ids"))
            if not oids:
                oids = self._p18_oids.get(finding_id, ())
            remediated = self._p18_remediated.get(finding_id)
            out.append(
                FindingRecord(
                    finding_id=finding_id,
                    corpus=CORPUS_PHASE17,
                    finding_type=empty_to_none(row.get("detector"))
                    or "experimental_anomaly",
                    company_id=row.get("company_id") or "",
                    ticker=row.get("company_id") or "",
                    company_name=empty_to_none(row.get("company_name")),
                    financial_year=parse_optional_int(row.get("financial_year")),
                    reporting_basis=empty_to_none(row.get("reporting_basis")),
                    source_phase=empty_to_none(row.get("phase")) or "phase17",
                    detector=empty_to_none(row.get("detector")),
                    metric_name=empty_to_none(row.get("financial_metric")),
                    severity=None,
                    explanation=empty_to_none(row.get("explanation")),
                    explanation_id=None,
                    evidence_completeness=(
                        empty_to_none((remediated or {}).get("evidence_status"))
                        or ("complete" if oids else "incomplete")
                    ),
                    evidence_available=bool(oids),
                    observation_ids=oids,
                    experimental=True,
                    provenance={
                        "source_file": (
                            "data/processed/phase17_experimental_evaluation/new_findings.csv"
                        ),
                        "eligibility_gate": empty_to_none(row.get("eligibility_gate")),
                        "phase18_lineage_applied": finding_id in self._p18_remediated
                        or finding_id in self._p18_oids,
                        "research_limitations_note": (
                            "Phase 17 experimental overlay only; not a canonical gate rewrite. "
                            "Not confirmed fraud."
                        ),
                    },
                )
            )
        return out

    def counts_by_corpus(self) -> dict[str, int]:
        return {
            CORPUS_PHASE13: len(self._phase13),
            CORPUS_PHASE14: len(self._phase14),
            CORPUS_PHASE17: len(self._phase17),
        }

    def list_corpus(self, corpus: str) -> list[FindingRecord]:
        if corpus == CORPUS_PHASE13:
            return list(self._phase13)
        if corpus == CORPUS_PHASE14:
            return list(self._phase14)
        if corpus == CORPUS_PHASE17:
            return list(self._phase17)
        raise ValueError(f"Unknown corpus: {corpus}")

    def corpora_for(self, finding_id: str) -> list[str]:
        """Return all corpora containing this finding_id (for ambiguity detection)."""
        return [
            c
            for c in (CORPUS_PHASE13, CORPUS_PHASE14, CORPUS_PHASE17)
            if (c, finding_id) in self._by_key
        ]

    def get(self, finding_id: str, *, corpus: str | None = None) -> FindingRecord | None:
        if corpus:
            return self._by_key.get((corpus, finding_id))
        matches = self.corpora_for(finding_id)
        if not matches:
            return None
        if len(matches) > 1:
            # Callers that need a single record must pass corpus explicitly.
            return None
        return self._by_key.get((matches[0], finding_id))

    def list(
        self,
        *,
        corpus: str | None = None,
        company_id: str | None = None,
        experimental: bool | None = None,
        limit: int | None = None,
    ) -> list[FindingRecord]:
        if corpus:
            records = self.list_corpus(corpus)
        else:
            # Concatenate with explicit corpus tags — never a summed "total anomalies".
            records = self._phase13 + self._phase14 + self._phase17
        out: list[FindingRecord] = []
        for rec in records:
            if company_id and rec.company_id.upper() != company_id.upper():
                continue
            if experimental is not None and rec.experimental != experimental:
                continue
            out.append(rec)
            if limit is not None and len(out) >= limit:
                break
        return out
