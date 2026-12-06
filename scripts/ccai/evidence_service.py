"""Read-only evidence access following Phase 1 join relationships."""

from __future__ import annotations

import hashlib

from .models import EvidenceRecord
from .paths import (
    PHASE13_FINDING_EVIDENCE,
    PHASE17_FINDING_EVIDENCE,
    PHASE18_OBSERVATION_MAPPING,
)
from .pdf_allowlist import is_path_allowlisted, normalize_repo_relative
from .source_loader import cached_csv, empty_to_none, parse_optional_int


def _stable_evidence_id(
    corpus: str,
    finding_id: str,
    observation_id: str | None,
    metric_name: str | None,
    pdf_page: int | None,
    seq: int,
) -> str:
    material = "|".join(
        [
            corpus,
            finding_id,
            observation_id or "",
            metric_name or "",
            "" if pdf_page is None else str(pdf_page),
            str(seq),
        ]
    )
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()[:16].upper()
    return f"EV_{corpus}_{digest}"


class EvidenceService:
    def __init__(self, *, pdf_allowlist: set[str] | None = None) -> None:
        self._allowlist = pdf_allowlist or set()
        self._records: list[EvidenceRecord] = []
        self._by_id: dict[str, EvidenceRecord] = {}
        self._by_finding: dict[str, list[EvidenceRecord]] = {}
        self._load_phase13()
        self._load_phase17()
        self._load_phase18_mappings_as_links()

    def set_allowlist(self, allowlist: set[str]) -> None:
        self._allowlist = set(allowlist)
        updated: list[EvidenceRecord] = []
        self._by_id.clear()
        self._by_finding.clear()
        for rec in self._records:
            flagged = EvidenceRecord(
                evidence_id=rec.evidence_id,
                finding_id=rec.finding_id,
                corpus=rec.corpus,
                explanation_id=rec.explanation_id,
                observation_id=rec.observation_id,
                company_id=rec.company_id,
                financial_year=rec.financial_year,
                reporting_basis=rec.reporting_basis,
                metric_name=rec.metric_name,
                description=rec.description,
                financial_value=rec.financial_value,
                unit=rec.unit,
                currency=rec.currency,
                pdf_relative_path=rec.pdf_relative_path,
                pdf_page=rec.pdf_page,
                report_filename=rec.report_filename,
                allowlisted=is_path_allowlisted(rec.pdf_relative_path, self._allowlist),
                missing_fields=rec.missing_fields,
                provenance=rec.provenance,
            )
            updated.append(flagged)
            self._by_id[flagged.evidence_id] = flagged
            self._by_finding.setdefault(flagged.finding_id, []).append(flagged)
        self._records = updated

    def _register(self, rec: EvidenceRecord) -> None:
        self._records.append(rec)
        self._by_id[rec.evidence_id] = rec
        self._by_finding.setdefault(rec.finding_id, []).append(rec)

    def _missing(self, row: dict[str, str], fields: list[str]) -> tuple[str, ...]:
        missing: list[str] = []
        for field in fields:
            if not empty_to_none(row.get(field)):
                missing.append(field)
        return tuple(missing)

    def _load_phase13(self) -> None:
        rows = cached_csv(str(PHASE13_FINDING_EVIDENCE.resolve()))
        for seq, row in enumerate(rows):
            finding_id = row.get("source_finding_id") or ""
            oid = empty_to_none(row.get("source_observation_id"))
            metric = empty_to_none(row.get("metric_name"))
            page = parse_optional_int(row.get("pdf_page"))
            pdf = normalize_repo_relative(row.get("pdf_relative_path"))
            missing = self._missing(
                row,
                ["source_observation_id", "pdf_relative_path", "pdf_page"],
            )
            label = empty_to_none(row.get("original_statement_label"))
            description = None
            if metric or label:
                description = f"{metric or 'metric'}: {label or ''}".strip(": ")
            rec = EvidenceRecord(
                evidence_id=_stable_evidence_id(
                    "phase13", finding_id, oid, metric, page, seq
                ),
                finding_id=finding_id,
                corpus="phase13_evidence",
                explanation_id=empty_to_none(row.get("explanation_id")),
                observation_id=oid,
                company_id=None,  # join via observation / finding
                financial_year=parse_optional_int(row.get("financial_year")),
                reporting_basis=empty_to_none(row.get("reporting_basis")),
                metric_name=metric,
                description=description,
                financial_value=empty_to_none(row.get("financial_value")),
                unit=empty_to_none(row.get("unit")),
                currency=empty_to_none(row.get("currency")),
                pdf_relative_path=pdf,
                pdf_page=page,
                report_filename=empty_to_none(row.get("report_filename")),
                allowlisted=is_path_allowlisted(pdf, self._allowlist),
                missing_fields=missing,
                provenance={
                    "source_file": "data/processed/phase13/finding_evidence.csv",
                    "availability_status": empty_to_none(row.get("availability_status")),
                    "extraction_status": empty_to_none(row.get("extraction_status")),
                },
            )
            self._register(rec)

    def _load_phase17(self) -> None:
        rows = cached_csv(str(PHASE17_FINDING_EVIDENCE.resolve()))
        for seq, row in enumerate(rows):
            finding_id = row.get("source_finding_id") or ""
            oid = empty_to_none(row.get("source_observation_id"))
            metric = empty_to_none(row.get("metric_name"))
            page = parse_optional_int(row.get("pdf_page"))
            pdf = normalize_repo_relative(row.get("pdf_relative_path"))
            missing = self._missing(
                row,
                ["source_observation_id", "pdf_relative_path", "pdf_page"],
            )
            label = empty_to_none(row.get("original_statement_label"))
            description = None
            if metric or label:
                description = f"{metric or 'metric'}: {label or ''}".strip(": ")
            rec = EvidenceRecord(
                evidence_id=_stable_evidence_id(
                    "phase17", finding_id, oid, metric, page, seq
                ),
                finding_id=finding_id,
                corpus="phase17_evidence",
                explanation_id=empty_to_none(row.get("explanation_id")),
                observation_id=oid,
                company_id=None,
                financial_year=parse_optional_int(row.get("financial_year")),
                reporting_basis=empty_to_none(row.get("reporting_basis")),
                metric_name=metric,
                description=description,
                financial_value=empty_to_none(row.get("financial_value")),
                unit=empty_to_none(row.get("unit")),
                currency=empty_to_none(row.get("currency")),
                pdf_relative_path=pdf,
                pdf_page=page,
                report_filename=empty_to_none(row.get("report_filename")),
                allowlisted=is_path_allowlisted(pdf, self._allowlist),
                missing_fields=missing,
                provenance={
                    "source_file": (
                        "data/processed/phase17_experimental_evaluation/"
                        "experimental_finding_evidence.csv"
                    ),
                    "experimental": True,
                },
            )
            self._register(rec)

    def _load_phase18_mappings_as_links(self) -> None:
        """Expose Phase 18 lineage OIDs as supplemental evidence links (not invented values)."""
        rows = cached_csv(str(PHASE18_OBSERVATION_MAPPING.resolve()))
        for seq, row in enumerate(rows):
            finding_id = empty_to_none(row.get("finding_id")) or ""
            oid = empty_to_none(row.get("observation_id"))
            pdf = normalize_repo_relative(row.get("source_pdf_relative_path"))
            page = parse_optional_int(row.get("source_pdf_page_number"))
            metric = empty_to_none(row.get("metric_name"))
            if empty_to_none(row.get("invented")) and str(row.get("invented")).lower() in {
                "yes",
                "true",
                "1",
            }:
                # Policy: never invent; skip rows marked invented.
                continue
            missing = tuple(
                f
                for f, v in [
                    ("observation_id", oid),
                    ("source_pdf_relative_path", pdf),
                    ("source_pdf_page_number", page),
                ]
                if not v and v != 0
            )
            rec = EvidenceRecord(
                evidence_id=_stable_evidence_id(
                    "phase18", finding_id, oid, metric, page, seq
                ),
                finding_id=finding_id,
                corpus="phase18_lineage",
                explanation_id=None,
                observation_id=oid,
                company_id=empty_to_none(row.get("company_id")),
                financial_year=parse_optional_int(row.get("financial_year")),
                reporting_basis=empty_to_none(row.get("reporting_basis")),
                metric_name=metric,
                description=f"Phase 18 lineage mapping ({empty_to_none(row.get('role')) or 'link'})",
                financial_value=None,
                unit=None,
                currency=None,
                pdf_relative_path=pdf,
                pdf_page=page,
                report_filename=empty_to_none(row.get("source_report_filename")),
                allowlisted=is_path_allowlisted(pdf, self._allowlist),
                missing_fields=missing,
                provenance={
                    "source_file": (
                        "data/processed/phase18_evidence_lineage/observation_mapping.csv"
                    ),
                    "pdf_file_exists": empty_to_none(row.get("pdf_file_exists")),
                    "lineage_overlay": True,
                },
            )
            self._register(rec)

    def get(self, evidence_id: str) -> EvidenceRecord | None:
        return self._by_id.get(evidence_id)

    def for_finding(self, finding_id: str) -> list[EvidenceRecord]:
        return list(self._by_finding.get(finding_id, []))

    def list(self, *, corpus: str | None = None, limit: int | None = None) -> list[EvidenceRecord]:
        out = [
            r
            for r in self._records
            if corpus is None or r.corpus == corpus
        ]
        if limit is not None:
            return out[:limit]
        return out

    def pdf_paths(self) -> list[str]:
        return [r.pdf_relative_path for r in self._records if r.pdf_relative_path]

    def count(self) -> int:
        return len(self._records)

    def missing_evidence_findings(self, finding_ids: list[str]) -> list[str]:
        """Return finding IDs that have no evidence rows (explicit gap report)."""
        return [fid for fid in finding_ids if fid not in self._by_finding]
