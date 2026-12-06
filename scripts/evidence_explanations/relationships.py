"""Relate Phase 7 and Phase 8 findings via shared financial concepts."""
from __future__ import annotations

from collections import defaultdict

from evidence_explanations.concepts import classify_relationship
from evidence_explanations.explain_templates import explain_combined


def build_relationships(internal: list[dict]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """
    Pair every Phase 7 finding with every Phase 8 finding in the same
    company-year-basis cell (and also record cross-basis not_related pairs
    within same company-year for auditability — limited to same company-year).
    """
    p7 = [x for x in internal if x["phase"] == "phase7"]
    p8 = [x for x in internal if x["phase"] == "phase8"]
    relationships: list[dict[str, str]] = []
    combined_explanations: list[dict[str, str]] = []
    seq = 0

    # Index P8 by company-year for efficiency; still check basis inside
    p8_by_cy: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for item in p8:
        u = item["unified"]
        p8_by_cy[(u["company_id"], u["financial_year"])].append(item)

    for left in p7:
        lu = left["unified"]
        candidates = p8_by_cy.get((lu["company_id"], lu["financial_year"]), [])
        for right in candidates:
            ru = right["unified"]
            rel_type, shared, reason, supporting = classify_relationship(
                company_id_1=lu["company_id"],
                company_id_2=ru["company_id"],
                year_1=lu["financial_year"],
                year_2=ru["financial_year"],
                basis_1=lu["reporting_basis"],
                basis_2=ru["reporting_basis"],
                concepts_1=left["concepts"],
                concepts_2=right["concepts"],
                id_1=lu["explanation_id"],
                id_2=ru["explanation_id"],
            )
            seq += 1
            relationships.append(
                {
                    "relationship_id": f"REL_{seq:05d}",
                    "explanation_id_1": lu["explanation_id"],
                    "explanation_id_2": ru["explanation_id"],
                    "source_finding_id_1": lu["source_finding_id"],
                    "source_finding_id_2": ru["source_finding_id"],
                    "company_id": lu["company_id"],
                    "financial_year": lu["financial_year"],
                    "reporting_basis_1": lu["reporting_basis"],
                    "reporting_basis_2": ru["reporting_basis"],
                    "relationship_type": rel_type,
                    "shared_financial_concept": shared,
                    "relationship_reason": reason,
                    "supporting_metric_ids": supporting,
                    "independent_confirmation": "no",
                    "note": (
                        "Related findings share concepts but are not independent confirmations"
                        if rel_type in {"related", "potentially_related"}
                        else ""
                    ),
                }
            )
            if rel_type == "related":
                combined_explanations.append(
                    explain_combined(
                        peer_internal=left,
                        cross_internal=right,
                        relationship_type=rel_type,
                        shared_concept=shared,
                        reason=reason,
                    )
                )

    return relationships, combined_explanations


def company_year_summaries(
    unified: list[dict[str, str]],
    relationships: list[dict[str, str]],
) -> list[dict[str, str]]:
    cells: dict[tuple[str, str, str], dict] = {}
    for u in unified:
        key = (u["company_id"], u["financial_year"], u["reporting_basis"])
        if key not in cells:
            cells[key] = {
                "company_id": u["company_id"],
                "company_name": u["company_name"],
                "sector": u["sector"],
                "financial_year": u["financial_year"],
                "reporting_basis": u["reporting_basis"],
                "phase7_findings": 0,
                "phase8_findings": 0,
                "insufficient_evidence_findings": 0,
                "explanation_ids": [],
            }
        cell = cells[key]
        cell["explanation_ids"].append(u["explanation_id"])
        if u["source_phase"] == "phase7":
            cell["phase7_findings"] += 1
        else:
            cell["phase8_findings"] += 1
        if u["explanation_status"] == "insufficient_evidence":
            cell["insufficient_evidence_findings"] += 1

    # Related counts per cell (basis-matched related/potentially_related)
    related_pairs = [
        r
        for r in relationships
        if r["relationship_type"] in {"related", "potentially_related"}
        and r["reporting_basis_1"] == r["reporting_basis_2"]
    ]
    related_by_cell: dict[tuple[str, str, str], int] = defaultdict(int)
    related_expl: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for r in related_pairs:
        key = (r["company_id"], r["financial_year"], r["reporting_basis_1"])
        related_by_cell[key] += 1
        related_expl[key].add(r["explanation_id_1"])
        related_expl[key].add(r["explanation_id_2"])

    rows: list[dict[str, str]] = []
    for key, cell in sorted(cells.items()):
        p7 = cell["phase7_findings"]
        p8 = cell["phase8_findings"]
        related_n = related_by_cell.get(key, 0)
        related_ids = related_expl.get(key, set())
        # peer-only / cross-only among this cell's findings
        # A finding is peer-only if no related/potentially_related link involving it
        peer_only = 0
        cross_only = 0
        for u_id, phase in [
            (eid, "phase7" if eid in [x for x in cell["explanation_ids"] if "_P7_" in x] else "phase8")
            for eid in cell["explanation_ids"]
        ]:
            pass
        for eid in cell["explanation_ids"]:
            in_related = eid in related_ids
            if "_P7_" in eid:
                if not in_related:
                    peer_only += 1
            else:
                if not in_related:
                    cross_only += 1

        if p7 and p8:
            mix = "both_peer_and_cross_statement"
        elif p7:
            mix = "peer_relative_only"
        elif p8:
            mix = "cross_statement_only"
        else:
            mix = "no_findings"

        total = p7 + p8
        explained = total - cell["insufficient_evidence_findings"]
        coverage = f"{explained}/{total}" if total else "0/0"

        rows.append(
            {
                "summary_id": f"CYS_{key[0]}_{key[1]}_{key[2]}",
                "company_id": cell["company_id"],
                "company_name": cell["company_name"],
                "sector": cell["sector"],
                "financial_year": cell["financial_year"],
                "reporting_basis": cell["reporting_basis"],
                "phase7_findings": str(p7),
                "phase8_findings": str(p8),
                "related_finding_pairs": str(related_n),
                "peer_only_findings": str(peer_only),
                "cross_statement_only_findings": str(cross_only),
                "insufficient_evidence_findings": str(
                    cell["insufficient_evidence_findings"]
                ),
                "finding_mix": mix,
                "overall_explanation_coverage": coverage,
                "fraud_score": "",  # intentionally blank — not produced
                "note": "No overall fraud score is assigned.",
            }
        )
    return rows
