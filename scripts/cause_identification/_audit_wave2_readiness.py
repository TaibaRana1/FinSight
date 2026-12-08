"""Read-only audit: Causes coverage gaps vs Mid-2 / dossier companies + Stage B readiness."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from cause_identification.eligibility import evaluate_company_eligibility  # noqa: E402
from cause_identification.metric_dictionary import (  # noqa: E402
    DEFAULT_COMPANY_TRACKS,
    OPTIONAL_COMPANIES,
    phase1_canonical_names,
)
from cause_identification.stage_b_loader import load_all_rows  # noqa: E402
import mid2_web  # noqa: E402


def main() -> int:
    rows = load_all_rows()
    canon = set(phase1_canonical_names())
    mid2 = [c["ticker"] for c in mid2_web.eligible_companies()["companies"]]
    dossier_trust_only = [
        "SYS",
        "HCAR",
        "HUBC",
        "ILP",
        "INDU",
        "KAPCO",
        "LUCK",
        "PRL",
        "SEARL",
    ]
    tier_a = list(DEFAULT_COMPANY_TRACKS)

    cov: dict[str, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
    metric_cov: dict[tuple[str, str], dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in rows:
        if r.period_designation != "current":
            continue
        if r.standardized_metric_name not in canon:
            continue
        if r.is_missing or r.analysis_value_pkr is None:
            continue
        cov[r.company_id][r.reporting_basis].add(int(r.financial_year))
        metric_cov[(r.company_id, r.reporting_basis)][int(r.financial_year)].add(
            r.standardized_metric_name
        )

    targets = sorted(set(mid2) | set(dossier_trust_only) | set(tier_a))
    results = []

    def best_track(cid: str):
        tracks = cov.get(cid) or {}
        if not tracks:
            return None, [], 0
        scored = []
        for basis, years in tracks.items():
            ys = sorted(years)
            latest = ys[-1] if ys else None
            nmet = len(metric_cov[(cid, basis)].get(latest, set())) if latest else 0
            scored.append((len(ys), nmet, basis, ys))
        scored.sort(reverse=True)
        length, nmet, basis, ys = scored[0]
        return basis, ys, nmet

    for cid in targets:
        basis, ys, nmet = best_track(cid)
        row = {
            "company_id": cid,
            "in_tier_a_causes": cid in DEFAULT_COMPANY_TRACKS,
            "in_mid2_eligible": cid in mid2,
            "in_dossier_trust_only_priority": cid in dossier_trust_only,
            "optional_listed": cid in OPTIONAL_COMPANIES,
            "best_basis": basis,
            "years": ys,
            "n_years": len(ys),
            "metrics_in_latest_year": nmet,
        }
        if basis is None:
            row.update(
                {
                    "eligibility_status": "NO_STAGE_B",
                    "n_eligible_metrics": 0,
                    "n_partial_metrics": 0,
                    "research_batch_hint": "needs_stage_b_or_mid2_ingest",
                    "notes": ["no Stage B current observations for Causes metrics"],
                }
            )
            results.append(row)
            continue

        cre = evaluate_company_eligibility(
            company_id=cid,
            reporting_basis=basis,
            observations=rows,
            include_optional_scope=True,
        )
        notes = []
        if cid in OPTIONAL_COMPANIES:
            notes.append("listed_as_OPTIONAL_COMPANIES in metric_dictionary")
        if len(ys) < 3:
            notes.append("fewer_than_3_years_on_best_track")
        if cre.company_eligibility_status in {"ELIGIBLE", "PARTIALLY_ELIGIBLE"} and cid not in DEFAULT_COMPANY_TRACKS:
            notes.append("stage_b_research_ready_candidate")
        if cid in DEFAULT_COMPANY_TRACKS:
            batch = "already_integrated"
        elif cre.company_eligibility_status in {"ELIGIBLE", "PARTIALLY_ELIGIBLE"} and len(ys) >= 3:
            batch = "wave2_research_ready"
        elif cre.company_eligibility_status in {"ELIGIBLE", "PARTIALLY_ELIGIBLE"}:
            batch = "wave2_thin_history"
        elif basis is not None:
            batch = "wave2_needs_metric_repair"
        else:
            batch = "blocked"
        row.update(
            {
                "eligibility_status": cre.company_eligibility_status,
                "n_eligible_metrics": len(cre.metrics_eligible),
                "n_partial_metrics": len(cre.metrics_partial),
                "eligible_metrics": list(cre.metrics_eligible),
                "research_batch_hint": batch,
                "notes": notes or ["-"],
            }
        )
        results.append(row)

    by_batch: dict[str, list[str]] = defaultdict(list)
    for r in results:
        by_batch[r["research_batch_hint"]].append(r["company_id"])

    out = {
        "audit_title": "Causes Wave 2 readiness audit",
        "tier_a_integrated": tier_a,
        "optional_companies_constant": list(OPTIONAL_COMPANIES),
        "mid2_eligible_count": len(mid2),
        "priority_trust_only": dossier_trust_only,
        "batch_summary": {k: sorted(v) for k, v in sorted(by_batch.items())},
        "companies": results,
    }
    out_path = _ROOT / "CAUSES_WAVE2_READINESS_AUDIT.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["batch_summary"], indent=2))
    print("wrote", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
