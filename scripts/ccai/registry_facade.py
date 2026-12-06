"""Read-only registry facade across research / metadata / Enterprise lanes.

Does not mutate source CSVs, Prisma, or eligibility gates. Enterprise tenants
are not loaded here (orthogonal cuid namespace); the facade only exposes the
``transaction_intelligence_available`` flag as False unless a future explicit
mapping is supplied by the caller.
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .paths import (
    AUTHORITATIVE_INVENTORY,
    CANONICAL_READINESS,
    EXCLUSION_DECISIONS,
    EXPANDED_COMPANIES,
    METADATA_COMPANIES,
    PHASE17_OVERLAY,
)
from .readonly_guard import open_research_text


@dataclass(frozen=True)
class CompanyAvailability:
    company_id: str
    canonical_ticker: str
    display_name: str
    industry: str
    peer_sector: str
    reporting_periods_available: tuple[int, ...]
    data_source_provenance: dict[str, Any]
    report_trust_available: bool
    transaction_intelligence_available: bool
    ccai_available: bool
    ccai_flags: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with open_research_text(path, "r", newline="") as fh:
        return list(csv.DictReader(fh))


def _parse_years(raw: str | None) -> tuple[int, ...]:
    if not raw:
        return ()
    years: list[int] = []
    for part in str(raw).replace("|", ";").split(";"):
        part = part.strip()
        if not part:
            continue
        # Accept FY2022 or 2022
        digits = "".join(ch for ch in part if ch.isdigit())
        if len(digits) >= 4:
            years.append(int(digits[-4:]))
    return tuple(sorted(set(years)))


def _yes(value: str | None) -> bool:
    return str(value or "").strip().lower() == "yes"


class RegistryFacade:
    """In-memory join of the three logical company collections."""

    # Mid-2 Report Trust demo issuer present in research universe
    _REPORT_TRUST_TICKERS = frozenset({"SYS"})

    def __init__(self) -> None:
        self._rows = self._build()

    def _build(self) -> dict[str, CompanyAvailability]:
        expanded = {r["company_id"]: r for r in _read_csv(EXPANDED_COMPANIES)}
        metadata = {r["ticker"]: r for r in _read_csv(METADATA_COMPANIES)}
        inventory = {r["company_id"]: r for r in _read_csv(AUTHORITATIVE_INVENTORY)}
        readiness = {r["company_id"]: r for r in _read_csv(CANONICAL_READINESS)}

        exclusions = _read_csv(EXCLUSION_DECISIONS)
        shell_only = {
            r["subject"].strip().upper()
            for r in exclusions
            if r.get("decision") == "retain_excluded_shell"
            or "SHELL" in (r.get("decision_id") or "").upper()
        }
        catalogue_only_pdf = {
            r["subject"].strip().upper()
            for r in exclusions
            if "CATALOGUE_ONLY" in (r.get("decision_id") or "").upper()
        }

        overlay: dict[str, dict[str, str]] = {}
        if PHASE17_OVERLAY.exists():
            overlay = {r["company_id"]: r for r in _read_csv(PHASE17_OVERLAY)}

        out: dict[str, CompanyAvailability] = {}
        for cid, row in expanded.items():
            inv = inventory.get(cid, {})
            ready = readiness.get(cid, {})
            is_shell = cid in shell_only or str(inv.get("research_shell", "")).lower() == "yes"
            usable_obs = int(float(inv.get("usable_current_after") or 0) or 0)
            peer = _yes(inv.get("canonical_participate_peer") or ready.get("participate_peer_relative"))
            cross = _yes(
                inv.get("canonical_participate_cross") or ready.get("participate_cross_statement")
            )
            hist = _yes(
                inv.get("canonical_participate_historical") or ready.get("participate_historical")
            )
            evidence = _yes(
                inv.get("canonical_participate_evidence")
                or ready.get("participate_evidence_explanations")
            )
            promotions = (inv.get("phase17_experimental_promotions") or "none").strip()
            experimental = promotions.lower() not in {"", "none", "no"}

            # CCAI available: in research universe, not shell, has usable observations
            # or experimental promotion present for inspection (still labelled experimental).
            ccai_available = (not is_shell) and (usable_obs > 0 or experimental)

            periods = _parse_years(
                inv.get("years_usable_after") or row.get("years_with_observations")
            )
            industry = inv.get("industry") or row.get("industry") or row.get("sector") or ""

            out[cid] = CompanyAvailability(
                company_id=cid,
                canonical_ticker=row.get("ticker") or cid,
                display_name=row.get("company_name") or inv.get("company_name") or cid,
                industry=industry,
                peer_sector=row.get("peer_sector") or industry,
                reporting_periods_available=periods,
                data_source_provenance={
                    "collection_pilot_v1": cid in metadata,
                    "research_universe_v1": True,
                    "pdf_on_disk": int(float(inv.get("annual_pdfs_on_disk") or row.get("local_pdf_count") or 0) or 0)
                    > 0,
                    "dataset_source": row.get("dataset_source")
                    or inv.get("dataset_source")
                    or "",
                    "catalogue_only_pdf_subject": False,
                },
                # Report Trust Mid-2 SYS demo only for SYS today; Mid-1 US tickers are outside this facade.
                report_trust_available=cid in self._REPORT_TRUST_TICKERS,
                # Enterprise tenants are cuid-based; no automatic PSX mapping.
                transaction_intelligence_available=False,
                ccai_available=ccai_available,
                ccai_flags={
                    "shell_only": is_shell,
                    "catalogue_only_pdf": False,
                    "frozen_participate_peer": peer,
                    "frozen_participate_cross": cross,
                    "frozen_participate_historical": hist,
                    "frozen_participate_evidence": evidence,
                    "phase17_experimental": experimental,
                    "phase17_experimental_promotions": promotions,
                    "overlay_source": (overlay.get(cid) or {}).get("overlay_source", ""),
                },
            )

        # Catalogue-only PDF issuers (e.g. PSO) are recorded for transparency but
        # are NOT promoted into research_universe membership.
        for subject in sorted(catalogue_only_pdf):
            if subject in out:
                continue
            out[subject] = CompanyAvailability(
                company_id=subject,
                canonical_ticker=subject,
                display_name=subject,
                industry="",
                peer_sector="",
                reporting_periods_available=(),
                data_source_provenance={
                    "collection_pilot_v1": False,
                    "research_universe_v1": False,
                    "pdf_on_disk": True,
                    "dataset_source": "catalogue_only",
                    "catalogue_only_pdf_subject": True,
                },
                report_trust_available=False,
                transaction_intelligence_available=False,
                ccai_available=False,
                ccai_flags={
                    "shell_only": False,
                    "catalogue_only_pdf": True,
                    "frozen_participate_peer": False,
                    "frozen_participate_cross": False,
                    "frozen_participate_historical": False,
                    "frozen_participate_evidence": False,
                    "phase17_experimental": False,
                    "phase17_experimental_promotions": "none",
                    "overlay_source": "",
                },
            )

        return out

    def list_companies(self) -> list[CompanyAvailability]:
        return [self._rows[k] for k in sorted(self._rows)]

    def get(self, company_id: str) -> CompanyAvailability | None:
        return self._rows.get(company_id.upper())

    def research_universe(self) -> list[CompanyAvailability]:
        return [
            c
            for c in self.list_companies()
            if c.data_source_provenance.get("research_universe_v1")
        ]

    def ccai_selectable(self) -> list[CompanyAvailability]:
        return [c for c in self.list_companies() if c.ccai_available]

    def as_dicts(self) -> list[dict[str, Any]]:
        return [c.to_dict() for c in self.list_companies()]


def iter_availability() -> Iterable[CompanyAvailability]:
    yield from RegistryFacade().list_companies()
