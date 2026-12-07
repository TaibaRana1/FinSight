"""High-level dossier builders for supported companies."""

from __future__ import annotations

from typing import Any

from platform_kernel.adapters.mid2_sys_trust import adapt_mid2_sys_trust, mid2_artefacts_available
from platform_kernel.dossier.assembler import assemble_dossier
from platform_kernel.identity import list_companies


def build_sys_trust_dossier() -> dict[str, Any]:
    if not mid2_artefacts_available():
        raise FileNotFoundError("Mid-2 SYS Trust artefacts are not available on disk.")
    adapted = adapt_mid2_sys_trust(company_id="SYS")
    return assemble_dossier(
        company_id="SYS",
        findings=adapted["findings"],
        provenance=adapted["provenance"],
        summaries=adapted["summaries"],
        analysis_run_id=adapted["analysis_run_id"],
        report_excerpt=adapted.get("report_excerpt"),
    )


def dossier_catalog() -> dict[str, Any]:
    companies = []
    for c in list_companies():
        companies.append(
            {
                "company_id": c.company_id,
                "display_name": c.display_name,
                "dossier_supported": c.company_id == "SYS" and mid2_artefacts_available(),
                "lanes": c.lanes,
            }
        )
    return {"companies": companies, "default_company_id": "SYS"}
