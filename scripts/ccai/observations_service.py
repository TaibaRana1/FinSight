"""Read-only access to Phase 15 Stage B corrected observations."""

from __future__ import annotations

from .models import ObservationRecord
from .paths import PHASE15_CORRECTED_OBSERVATIONS
from .source_loader import (
    cached_csv,
    empty_to_none,
    parse_optional_float,
    parse_optional_int,
    parse_yes_no,
)


def _rows() -> tuple[dict[str, str], ...]:
    return cached_csv(str(PHASE15_CORRECTED_OBSERVATIONS.resolve()))


def _map_row(row: dict[str, str]) -> ObservationRecord:
    # Preserve missing values as None — never coerce blank analysis_value_pkr to 0.
    analysis = empty_to_none(row.get("analysis_value_pkr"))
    numeric = empty_to_none(row.get("original_value_numeric"))
    return ObservationRecord(
        observation_id=row["observation_id"],
        company_id=row.get("company_id") or "",
        ticker=row.get("ticker") or row.get("company_id") or "",
        company_name=empty_to_none(row.get("company_name")),
        metric_name=empty_to_none(row.get("metric_name")),
        standardized_metric_name=empty_to_none(row.get("standardized_metric_name")),
        financial_year=parse_optional_int(row.get("financial_year")),
        reporting_period=empty_to_none(row.get("reporting_period")),
        reporting_basis=empty_to_none(row.get("reporting_basis")),
        observed_value_text=empty_to_none(row.get("original_value_text")),
        observed_value_numeric=parse_optional_float(numeric),
        analysis_value_pkr=parse_optional_float(analysis),
        unit=empty_to_none(row.get("unit")),
        currency=empty_to_none(row.get("currency")),
        is_missing=parse_yes_no(row.get("is_missing")),
        quarantine_flag=empty_to_none(row.get("quarantine_flag")),
        source_pdf_relative_path=empty_to_none(row.get("source_pdf_relative_path")),
        source_pdf_page_number=parse_optional_int(row.get("source_pdf_page_number")),
        provenance={
            "source_file": "data/processed/phase15_dataset_remediation/stage_b/corrected_observations.csv",
            "dataset_source": empty_to_none(row.get("dataset_source")),
            "remediation_status": empty_to_none(row.get("remediation_status")),
            "availability_status": empty_to_none(row.get("availability_status")),
            "report_id": empty_to_none(row.get("report_id")),
        },
    )


class ObservationsService:
    def __init__(self) -> None:
        self._by_id = {r["observation_id"]: r for r in _rows()}

    def count(self) -> int:
        return len(self._by_id)

    def get(self, observation_id: str) -> ObservationRecord | None:
        row = self._by_id.get(observation_id)
        return _map_row(row) if row else None

    def list(
        self,
        *,
        company_id: str | None = None,
        financial_year: int | None = None,
        reporting_basis: str | None = None,
        metric: str | None = None,
        limit: int | None = None,
    ) -> list[ObservationRecord]:
        out: list[ObservationRecord] = []
        metric_l = metric.lower() if metric else None
        for oid in sorted(self._by_id):
            row = self._by_id[oid]
            if company_id and row.get("company_id", "").upper() != company_id.upper():
                continue
            if financial_year is not None and parse_optional_int(row.get("financial_year")) != financial_year:
                continue
            if reporting_basis and (row.get("reporting_basis") or "") != reporting_basis:
                continue
            if metric_l:
                m1 = (row.get("metric_name") or "").lower()
                m2 = (row.get("standardized_metric_name") or "").lower()
                if metric_l not in m1 and metric_l not in m2:
                    continue
            out.append(_map_row(row))
            if limit is not None and len(out) >= limit:
                break
        return out

    def bases_by_company(self) -> dict[str, list[str]]:
        bases: dict[str, set[str]] = {}
        for row in self._by_id.values():
            cid = row.get("company_id") or ""
            basis = empty_to_none(row.get("reporting_basis"))
            if not cid or not basis:
                continue
            bases.setdefault(cid, set()).add(basis)
        return {k: sorted(v) for k, v in sorted(bases.items())}

    def pdf_paths(self) -> list[str]:
        paths: list[str] = []
        for row in self._by_id.values():
            p = empty_to_none(row.get("source_pdf_relative_path"))
            if p:
                paths.append(p)
        return paths
