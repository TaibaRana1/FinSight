"""Orchestrate Phase 9 evidence-grounded explanations."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from evidence_explanations.explain_templates import explain_cross, explain_peer
from evidence_explanations.loaders import (
    index_observations_by_id,
    index_observations_by_key,
    index_ratios,
    load_phase_inputs,
    write_csv,
)
from evidence_explanations.relationships import build_relationships, company_year_summaries
from evidence_explanations.synthetic import run_synthetic_tests
from evidence_explanations.unify import build_unified_findings


def run_phase9(root: Path) -> dict[str, Any]:
    data = load_phase_inputs(root)
    by_id = index_observations_by_id(data["observations"])
    by_key = index_observations_by_key(data["observations"])
    ratios_by_key = index_ratios(data["ratios"])

    unified, evidence_rows, exclusions, internal = build_unified_findings(
        p7_rows=data["peer_results"],
        p8_rows=data["cross_results"],
        by_id=by_id,
        by_key=by_key,
        ratios_by_key=ratios_by_key,
    )

    relationships, combined = build_relationships(internal)

    explanations: list[dict[str, str]] = []
    for item in internal:
        if item["phase"] == "phase7":
            explanations.append(explain_peer(item))
        else:
            explanations.append(explain_cross(item))

    # Annotate individual explanations with related partner IDs
    related_map: dict[str, list[str]] = {}
    for rel in relationships:
        if rel["relationship_type"] in {"related", "potentially_related"}:
            related_map.setdefault(rel["explanation_id_1"], []).append(
                rel["explanation_id_2"]
            )
            related_map.setdefault(rel["explanation_id_2"], []).append(
                rel["explanation_id_1"]
            )
    for exp in explanations:
        partners = related_map.get(exp["explanation_id"], [])
        exp["related_explanation_ids"] = ";".join(sorted(set(partners)))
        if partners:
            exp["combined_with_note"] = (
                "Has concept-linked findings; see finding_relationships.csv — "
                "not independent confirmation"
            )

    explanations.extend(combined)
    summaries = company_year_summaries(unified, relationships)
    synthetic_rows = run_synthetic_tests()

    return {
        "unified_findings": unified,
        "finding_evidence": evidence_rows,
        "finding_relationships": relationships,
        "explanations": explanations,
        "company_year_explanation_summary": summaries,
        "explanation_exclusions": exclusions,
        "synthetic_test_results": synthetic_rows,
        "meta": {
            "p7_input_rows": len(data["peer_results"]),
            "p8_input_rows": len(data["cross_results"]),
            "p7_findings": sum(1 for u in unified if u["source_phase"] == "phase7"),
            "p8_findings": sum(1 for u in unified if u["source_phase"] == "phase8"),
        },
    }


def validate_outputs(
    *,
    root: Path,
    result: dict[str, Any],
    by_id: dict[str, dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """Structural validation checks (recorded in evaluation)."""
    checks: list[dict[str, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append(
            {
                "check_id": name,
                "result": "pass" if ok else "fail",
                "detail": detail,
            }
        )

    unified = result["unified_findings"]
    evidence = result["finding_evidence"]
    relationships = result["finding_relationships"]
    explanations = result["explanations"]

    # Every unified finding maps to original id
    check(
        "unified_has_source_finding_id",
        all(u.get("source_finding_id") for u in unified),
        f"n={len(unified)}",
    )

    # Evidence maps to Phase 6 observation when ID present
    if by_id is None:
        data = load_phase_inputs(root)
        by_id = index_observations_by_id(data["observations"])
    bad_obs = [
        e
        for e in evidence
        if e.get("source_observation_id") and e["source_observation_id"] not in by_id
    ]
    check(
        "evidence_observation_ids_exist_in_phase6",
        len(bad_obs) == 0,
        f"bad={len(bad_obs)}",
    )

    # Provenance pages/filenames match Phase 6 when observation present
    page_mismatches = 0
    for e in evidence:
        oid = e.get("source_observation_id")
        if not oid or oid not in by_id:
            continue
        src = by_id[oid]
        if e.get("pdf_page") and str(src.get("source_pdf_page_number", "")) != str(
            e.get("pdf_page")
        ):
            page_mismatches += 1
        if e.get("report_filename") and src.get("source_report_filename") != e.get(
            "report_filename"
        ):
            page_mismatches += 1
    check(
        "evidence_provenance_matches_phase6",
        page_mismatches == 0,
        f"mismatches={page_mismatches}",
    )

    # No reporting-basis mix inside a single evidence row vs unified finding
    basis_mix = 0
    u_by_id = {u["explanation_id"]: u for u in unified}
    for e in evidence:
        u = u_by_id.get(e["explanation_id"])
        if u and e.get("reporting_basis") and e["reporting_basis"] != u["reporting_basis"]:
            basis_mix += 1
    check("no_basis_mix_in_evidence", basis_mix == 0, f"mix={basis_mix}")

    # Synthetic not in real files
    check(
        "no_synthetic_in_unified",
        all("SYN_" not in u["source_finding_id"] for u in unified)
        and all(u["company_id"] != "SYNCO" for u in unified),
    )

    # Explanations reproducible field presence
    check(
        "explanations_have_text",
        all(x.get("explanation_text") for x in explanations),
        f"n={len(explanations)}",
    )

    # Related pairs marked not independent confirmation
    related = [r for r in relationships if r["relationship_type"] == "related"]
    check(
        "related_not_independent_confirmation",
        all(r.get("independent_confirmation") == "no" for r in related),
        f"related_pairs={len(related)}",
    )

    # No fraud score in company-year summary
    summaries = result["company_year_explanation_summary"]
    check(
        "no_fraud_score_populated",
        all(not (s.get("fraud_score") or "").strip() for s in summaries),
    )

    # Status counters
    check(
        "counts_p7_p8",
        result["meta"]["p7_findings"] + result["meta"]["p8_findings"] == len(unified),
        str(result["meta"]),
    )

    return checks


def write_outputs(out_dir: Path, result: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "unified_findings.csv", result["unified_findings"])
    write_csv(out_dir / "finding_evidence.csv", result["finding_evidence"])
    write_csv(out_dir / "finding_relationships.csv", result["finding_relationships"])
    write_csv(out_dir / "explanations.csv", result["explanations"])
    write_csv(
        out_dir / "company_year_explanation_summary.csv",
        result["company_year_explanation_summary"],
    )
    write_csv(out_dir / "explanation_exclusions.csv", result["explanation_exclusions"])
    write_csv(out_dir / "synthetic_test_results.csv", result["synthetic_test_results"])
