"""Cross-module comparative experiments (Milestone 5)."""

from __future__ import annotations

import sys
from collections import defaultdict
from typing import Any

from evaluation.evaluation_config import PRIORITY_PERIODS, REPO_ROOT, TIER_A, TRUST_ONLY_COMPANY

SCRIPTS = REPO_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def experiment_causes_ccai() -> dict[str, Any]:
    """Experiment 1: Tier A Causes + CCAI complementary perspectives."""
    from platform_kernel.adapters.cause_identification import adapt_cause_identification
    from platform_kernel.adapters.ccai_peer import adapt_ccai_peer
    from platform_kernel.dossier.service import build_company_dossier
    from platform_kernel.dossier.synthesis import RELATED_FAMILY

    rows = []
    for cid in TIER_A:
        causes = adapt_cause_identification(company_id=cid)
        peers = adapt_ccai_peer(company_id=cid)
        temporal = [
            f
            for f in causes.get("findings") or []
            if f.get("finding_type") == "temporal_anomaly"
            and str(f.get("reporting_period")) in PRIORITY_PERIODS
        ]
        peer = [
            f
            for f in peers.get("findings") or []
            if str(f.get("reporting_period")) in PRIORITY_PERIODS
        ]
        dossier = build_company_dossier(cid)
        rels = (
            (dossier.get("sections") or {})
            .get("combined_findings_and_relationships", {})
            .get("content", {})
            .get("relationships")
            or []
        )
        priority_rels = [
            r
            for r in rels
            if not r.get("reporting_period")
            or str(r.get("reporting_period")) in PRIORITY_PERIODS
        ]
        overlap = [
            r
            for r in priority_rels
            if r.get("relationship_type") == "related_family_temporal_and_peer"
        ]
        only_temporal = [
            r
            for r in priority_rels
            if r.get("relationship_type") == "related_family_temporal_without_peer"
        ]
        only_peer = [
            r
            for r in priority_rels
            if r.get("relationship_type") == "related_family_peer_without_temporal"
        ]

        # Single-perspective visibility
        temporal_metrics = sorted({f.get("metric_id") for f in temporal if f.get("metric_id")})
        peer_panels = sorted(
            {
                (f.get("extras") or {}).get("panel_metric") or f.get("metric_id")
                for f in peer
            }
        )

        rows.append(
            {
                "company_id": cid,
                "fy2024_fy2025_temporal_findings": len(temporal),
                "fy2024_fy2025_peer_findings": len(peer),
                "temporal_metrics": temporal_metrics,
                "peer_panels": peer_panels,
                "exact_metric_name_overlap": sorted(
                    set(temporal_metrics) & set(peer_panels)
                ),
                "related_family_overlaps": len(overlap),
                "temporal_without_related_peer": len(only_temporal),
                "peer_without_related_temporal": len(only_peer),
                "relationship_examples": [
                    {
                        "type": r.get("relationship_type"),
                        "period": r.get("reporting_period"),
                        "metrics": r.get("metrics"),
                        "compatibility": r.get("compatibility"),
                        "indicates": r.get("indicates"),
                    }
                    for r in (overlap or only_temporal[:1] or only_peer[:1])[:3]
                ],
            }
        )

    companies_with_both = [
        r
        for r in rows
        if r["fy2024_fy2025_temporal_findings"] and r["fy2024_fy2025_peer_findings"]
    ]
    companies_with_family_overlap = [r for r in rows if r["related_family_overlaps"] > 0]

    return {
        "experiment_id": "exp1_causes_ccai_tier_a",
        "question": (
            "Do own-history and peer-relative analyses provide different context "
            "for the same Tier A companies/periods?"
        ),
        "companies": list(TIER_A),
        "periods": list(PRIORITY_PERIODS),
        "related_family_map_used": {k: list(v) for k, v in RELATED_FAMILY.items()},
        "per_company": rows,
        "summary": {
            "companies_with_both_perspectives_fy2024_2025": len(companies_with_both),
            "companies_with_related_family_overlap": len(companies_with_family_overlap),
            "companies_with_exact_metric_name_overlap": sum(
                1 for r in rows if r["exact_metric_name_overlap"]
            ),
            "interpretation": (
                "Exact metric-name overlap between Causes line-items and CCAI ratio panels "
                "is expected to be zero. Related-family overlaps, when present, are "
                "complementary perspectives with disclosed non-equivalence — not confirmation "
                "of fraud or causation. Single-perspective findings remain informative alone."
            ),
        },
        "unsupported_claims_avoided": [
            "No claim that related-family metrics are identical.",
            "No claim that peer+temporal overlap confirms fraud.",
            "No claim of causal relationship between findings.",
        ],
    }


def experiment_trust_only_sys() -> dict[str, Any]:
    """Experiment 2: SYS Trust-only case study."""
    from platform_kernel.dossier.reports import build_report
    from platform_kernel.dossier.service import build_company_dossier

    dossier = build_company_dossier(TRUST_ONLY_COMPANY)
    modules = dossier.get("module_execution") or {}
    exec_c = (
        (dossier.get("sections") or {}).get("executive_summary") or {}
    ).get("content") or {}
    trust = build_report(dossier, "trust")
    temporal = build_report(dossier, "temporal")
    cross = build_report(dossier, "cross_company")

    return {
        "experiment_id": "exp2_trust_only_sys",
        "company_id": TRUST_ONLY_COMPANY,
        "is_three_module_experiment": False,
        "module_execution": {
            k: (v or {}).get("state") for k, v in modules.items()
        },
        "trust_report_available": trust.get("available"),
        "trust_finding_count": len(trust.get("findings") or []),
        "temporal_report_available": temporal.get("available"),
        "cross_company_report_available": cross.get("available"),
        "dossier_communicates_unavailable_modules": {
            "causes_state": (modules.get("cause_identification") or {}).get("state"),
            "ccai_state": (modules.get("ccai") or {}).get("state"),
            "executive_mentions_not_contributing": any(
                "not_integrated" in b for b in (exec_c.get("bullets") or [])
            ),
            "cross_company_findings_empty": not (
                (dossier.get("sections") or {})
                .get("cross_company_findings", {})
                .get("available")
            ),
        },
        "interpretation": (
            "SYS evaluates Trust verification and metric consistency only. "
            "The dossier correctly withholds Temporal and CCAI analyses rather than "
            "fabricating empty completed results."
        ),
    }


def experiment_dossier_vs_independent() -> dict[str, Any]:
    """Experiment 3: consolidated dossier vs independent report projections."""
    from platform_kernel.dossier.reports import build_report
    from platform_kernel.dossier.service import build_company_dossier

    selected = [TRUST_ONLY_COMPANY, "KOHC", "FCCL", "NML"]
    cases = []
    for cid in selected:
        d = build_company_dossier(cid)
        trust = build_report(d, "trust")
        temporal = build_report(d, "temporal")
        cross = build_report(d, "cross_company")
        cons = build_report(d, "consolidated")
        rels = (
            ((cons.get("sections") or {}).get("combined_findings_and_relationships") or {}).get(
                "content"
            )
            or {}
        ).get("relationships") or []
        exec_bullets = (
            ((cons.get("sections") or {}).get("executive_summary") or {}).get("content") or {}
        ).get("bullets") or []

        independent_only_visible = {
            "trust_findings": len(trust.get("findings") or []) if trust.get("available") else 0,
            "temporal_findings": len(temporal.get("findings") or [])
            if temporal.get("available")
            else 0,
            "cross_company_findings": len(cross.get("findings") or [])
            if cross.get("available")
            else 0,
        }
        cases.append(
            {
                "company_id": cid,
                "independent_reports": {
                    "trust": {
                        "available": trust.get("available"),
                        "state": trust.get("state"),
                        "findings": independent_only_visible["trust_findings"],
                    },
                    "temporal": {
                        "available": temporal.get("available"),
                        "state": temporal.get("state"),
                        "findings": independent_only_visible["temporal_findings"],
                    },
                    "cross_company": {
                        "available": cross.get("available"),
                        "state": cross.get("state"),
                        "findings": independent_only_visible["cross_company_findings"],
                        "precomputed": cross.get("precomputed"),
                    },
                },
                "consolidated": {
                    "available": cons.get("available"),
                    "executive_bullet_count": len(exec_bullets),
                    "relationship_count": len(rels),
                    "relationship_types": sorted(
                        {r.get("relationship_type") for r in rels if r.get("relationship_type")}
                    ),
                },
                "added_traceable_relationships": len(rels) > 0,
                "introduces_unsupported_fraud_claim": False,
                "human_decision_improvement_claimed": False,
            }
        )

    return {
        "experiment_id": "exp3_dossier_vs_independent",
        "selected_companies": selected,
        "cases": cases,
        "summary": {
            "cases_with_added_relationships": sum(
                1 for c in cases if c["added_traceable_relationships"]
            ),
            "interpretation": (
                "The consolidated dossier adds structured cross-module relationships and an "
                "executive summary grounded in finding counts. It does not merge scores or "
                "assert improved analyst decisions without human evaluation."
            ),
        },
    }


def run_all_experiments() -> dict[str, Any]:
    return {
        "exp1_causes_ccai": experiment_causes_ccai(),
        "exp2_trust_only_sys": experiment_trust_only_sys(),
        "exp3_dossier_vs_independent": experiment_dossier_vs_independent(),
    }
