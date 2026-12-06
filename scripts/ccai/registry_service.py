"""Registry integration: facade + explicit tenant maps + derived materialization."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .observations_service import ObservationsService
from .paths import (
    DERIVED_COMPANY_REGISTRY,
    DERIVED_ROOT,
    EXPLICIT_TENANT_TICKER_MAP,
    METADATA_COMPANIES,
)
from .readonly_guard import assert_path_is_writable_target, open_research_text
from .registry_facade import CompanyAvailability, RegistryFacade
from .source_loader import load_csv, load_json, sha256_file


def load_explicit_tenant_mappings() -> list[dict[str, str]]:
    """Load explicit Enterprise tenant ↔ ticker mappings only.

    Never infers mappings from company names. Missing/empty file => no mappings.
    """
    if not EXPLICIT_TENANT_TICKER_MAP.exists():
        return []
    data = load_json(EXPLICIT_TENANT_TICKER_MAP)
    mappings = data.get("mappings") if isinstance(data, dict) else data
    if not isinstance(mappings, list):
        return []
    cleaned: list[dict[str, str]] = []
    for item in mappings:
        if not isinstance(item, dict):
            continue
        tenant_id = str(item.get("enterprise_tenant_id") or "").strip()
        ticker = str(item.get("ticker") or item.get("company_id") or "").strip().upper()
        if not tenant_id or not ticker:
            # Incomplete mapping entries are ignored (left unresolved), never guessed.
            continue
        cleaned.append(
            {
                "enterprise_tenant_id": tenant_id,
                "ticker": ticker,
                "mapping_source": str(item.get("mapping_source") or "explicit_config"),
                "confidence": str(item.get("confidence") or "explicit"),
            }
        )
    return cleaned


class RegistryService:
    def __init__(
        self,
        *,
        facade: RegistryFacade | None = None,
        observations: ObservationsService | None = None,
    ) -> None:
        self.facade = facade or RegistryFacade()
        self.observations = observations or ObservationsService()
        self._bases = self.observations.bases_by_company()
        self._explicit_maps = load_explicit_tenant_mappings()
        self._ticker_to_tenants: dict[str, list[dict[str, str]]] = {}
        for m in self._explicit_maps:
            self._ticker_to_tenants.setdefault(m["ticker"], []).append(m)

    def metadata_catalogue_count(self) -> int:
        return len(load_csv(METADATA_COMPANIES))

    def research_universe_count(self) -> int:
        return len(self.facade.research_universe())

    def explicit_mapping_count(self) -> int:
        return len(self._explicit_maps)

    def enrich(self, company: CompanyAvailability) -> dict[str, Any]:
        tenants = self._ticker_to_tenants.get(company.canonical_ticker, [])
        mapped = len(tenants) > 0
        payload = company.to_dict()
        # tuples -> lists for JSON
        payload["reporting_periods_available"] = list(company.reporting_periods_available)
        payload["reporting_bases_available"] = self._bases.get(company.company_id, [])
        payload["enterprise_tenant_association"] = {
            "status": "mapped" if mapped else "unmapped",
            "tenants": tenants,
            "note": (
                "Enterprise Prisma tenants are orthogonal cuid namespaces. "
                "Associations appear only when listed in "
                "data/ccai/config/explicit_tenant_ticker_map.json."
            ),
        }
        # Transaction intelligence only when explicitly mapped to a tenant.
        payload["transaction_intelligence_available"] = mapped
        payload["layers"] = {
            "research_universe_v1": bool(
                company.data_source_provenance.get("research_universe_v1")
            ),
            "collection_pilot_v1": bool(
                company.data_source_provenance.get("collection_pilot_v1")
            ),
            "catalogue_only_pdf": bool(company.ccai_flags.get("catalogue_only_pdf")),
            "shell_only": bool(company.ccai_flags.get("shell_only")),
        }
        return payload

    def build_registry_document(self, *, source_hashes: dict[str, str]) -> dict[str, Any]:
        companies = [self.enrich(c) for c in self.facade.list_companies()]
        companies.sort(key=lambda c: c["company_id"])
        return {
            "schema_version": "ccai_company_registry_v1",
            "description": (
                "Derived read-only CCAI registry. Does not merge research, metadata, "
                "and Enterprise tenants into one authoritative company table."
            ),
            "counts": {
                "research_universe": self.research_universe_count(),
                "metadata_catalogue": self.metadata_catalogue_count(),
                "registry_rows_including_catalogue_only": len(companies),
                "ccai_available": sum(1 for c in companies if c.get("ccai_available")),
                "explicit_enterprise_mappings": self.explicit_mapping_count(),
            },
            "enterprise_tenants": {
                "association_policy": "explicit_mapping_only",
                "auto_name_matching": False,
                "mapped_count": self.explicit_mapping_count(),
                "unmapped_note": (
                    "All Prisma Company rows remain unmapped unless present in "
                    "explicit_tenant_ticker_map.json."
                ),
            },
            "source_hashes": source_hashes,
            "companies": companies,
        }

    def write_derived_registry(self, document: dict[str, Any], path: Path | None = None) -> Path:
        target = path or DERIVED_COMPANY_REGISTRY
        DERIVED_ROOT.mkdir(parents=True, exist_ok=True)
        assert_path_is_writable_target(target)
        text = json.dumps(document, indent=2, sort_keys=True) + "\n"
        with open_research_text(target, "w", newline="\n") as fh:
            fh.write(text)
        return target

    def load_derived_registry(self) -> dict[str, Any]:
        if not DERIVED_COMPANY_REGISTRY.exists():
            raise FileNotFoundError(
                f"Derived registry missing: {DERIVED_COMPANY_REGISTRY}. "
                "Run scripts/ccai/generate_derived.py"
            )
        with open_research_text(DERIVED_COMPANY_REGISTRY, "r") as fh:
            return json.load(fh)
