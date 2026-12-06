"""Coverage, exclusions, quarantines, and corpus count summaries."""

from __future__ import annotations

from typing import Any

from .findings_service import (
    CORPUS_PHASE13,
    CORPUS_PHASE14,
    CORPUS_PHASE17,
    FindingsService,
)
from .observations_service import ObservationsService
from .paths import (
    EXCLUSION_DECISIONS,
    LUCK_QUARANTINE,
    METADATA_COMPANIES,
    PHASE16_COMPANY_READINESS,
    PHASE19_EVALUATION_LIMITATIONS,
)
from .registry_facade import RegistryFacade
from .source_loader import cached_csv, empty_to_none


class CoverageService:
    def __init__(
        self,
        *,
        registry: RegistryFacade | None = None,
        findings: FindingsService | None = None,
        observations: ObservationsService | None = None,
    ) -> None:
        self.registry = registry or RegistryFacade()
        self.findings = findings or FindingsService()
        self.observations = observations or ObservationsService()

    def research_limitations_excerpt(self) -> str:
        if not PHASE19_EVALUATION_LIMITATIONS.exists():
            return ""
        return PHASE19_EVALUATION_LIMITATIONS.read_text(encoding="utf-8")

    def exclusions(self) -> list[dict[str, str]]:
        return [dict(r) for r in cached_csv(str(EXCLUSION_DECISIONS.resolve()))]

    def quarantines(self) -> list[dict[str, str]]:
        return [dict(r) for r in cached_csv(str(LUCK_QUARANTINE.resolve()))]

    def summary(self) -> dict[str, Any]:
        universe = self.registry.research_universe()
        selectable = self.registry.ccai_selectable()
        metadata_n = len(cached_csv(str(METADATA_COMPANIES.resolve())))
        counts = self.findings.counts_by_corpus()
        bases = self.observations.bases_by_company()

        company_coverage = []
        for company in universe:
            cid = company.company_id
            company_coverage.append(
                {
                    "company_id": cid,
                    "ccai_available": company.ccai_available,
                    "shell_only": company.ccai_flags.get("shell_only"),
                    "reporting_periods": list(company.reporting_periods_available),
                    "reporting_bases": bases.get(cid, []),
                    "collection_pilot_v1": company.data_source_provenance.get(
                        "collection_pilot_v1"
                    ),
                    "phase17_experimental": company.ccai_flags.get("phase17_experimental"),
                }
            )

        readiness_rows = [
            dict(r) for r in cached_csv(str(PHASE16_COMPANY_READINESS.resolve()))
        ]

        return {
            "research_universe_count": len(universe),
            "metadata_catalogue_count": metadata_n,
            "ccai_selectable_count": len(selectable),
            "observation_count": self.observations.count(),
            "finding_counts_by_corpus": counts,
            "finding_count_note": (
                "Phase 13 / 14 / 17 are separate corpora and must not be summed "
                "as unique anomalies."
            ),
            "exclusions": self.exclusions(),
            "quarantine_count": len(self.quarantines()),
            "company_coverage": company_coverage,
            "phase16_readiness_row_count": len(readiness_rows),
            "experimental_only_finding_count": counts.get(CORPUS_PHASE17, 0),
            "limitations_keys": [
                "no_labelled_fraud_ground_truth",
                "no_precision_recall_claims",
                "small_peer_groups",
                "reporting_basis_comparability",
                "r5_capex_proxy",
                "severity_not_fraud_probability",
                "evidence_not_visual_pdf_audit",
                "phase17_experimental_only",
            ],
            "corpora": {
                CORPUS_PHASE13: {
                    "count": counts[CORPUS_PHASE13],
                    "source": "data/processed/phase13/unified_findings.csv",
                },
                CORPUS_PHASE14: {
                    "count": counts[CORPUS_PHASE14],
                    "source": "data/processed/phase14/peer_anomaly_results.csv",
                    "filter": "is_anomaly=yes",
                },
                CORPUS_PHASE17: {
                    "count": counts[CORPUS_PHASE17],
                    "source": "data/processed/phase17_experimental_evaluation/new_findings.csv",
                    "experimental": True,
                },
            },
        }
