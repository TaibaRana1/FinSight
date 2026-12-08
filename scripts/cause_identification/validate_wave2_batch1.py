"""Validate Wave 2 Batch 1 Phases 1–6 artefacts before dossier lane enablement."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WAVE2_ROOT = (
    REPO_ROOT / "data" / "cause_identification" / "wave2" / "batch1_strong_eligible"
).resolve()
FROZEN_ROOT = (REPO_ROOT / "data" / "cause_identification").resolve()

BATCH1_TRACKS = {
    "DGKC": "unconsolidated",
    "BWCL": "separate",
    "PIOC": "separate",
}

REQUIRED = {
    "phase1": (
        "summary.json",
        "financial_change_results.json",
        "company_eligibility_results.json",
        "phase1_full_results.json",
    ),
    "phase2": (
        "summary.json",
        "anomaly_results.json",
        "phase2_full_results.json",
        "exclusions_and_insufficient.json",
    ),
    "phase3": (
        "summary.json",
        "contribution_analyses.json",
        "component_contributions.json",
        "phase3_full_results.json",
    ),
    "phase4": (
        "summary.json",
        "relationship_results.json",
        "phase4_full_results.json",
    ),
    "phase5": (
        "summary.json",
        "explanations.json",
        "explanation_claims.json",
        "explanation_evidence.csv",
        "explanation_contributions.csv",
        "explanation_relationships.csv",
        "phase5_full_results.json",
        "validation_checks.csv",
    ),
    "phase6": (
        "summary.json",
        "interpretations.json",
        "coverage_report.json",
        "phase6_full_results.json",
        "validation_checks.csv",
    ),
}

FINGERPRINT_FILES = (
    ("phase1", "summary.json"),
    ("phase1", "financial_change_results.json"),
    ("phase1", "phase1_full_results.json"),
    ("phase2", "summary.json"),
    ("phase2", "anomaly_results.json"),
    ("phase2", "phase2_full_results.json"),
    ("phase3", "summary.json"),
    ("phase3", "contribution_analyses.json"),
    ("phase4", "summary.json"),
    ("phase4", "relationship_results.json"),
    ("phase5", "summary.json"),
    ("phase5", "explanations.json"),
    ("phase6", "summary.json"),
    ("phase6", "interpretations.json"),
)

# Baseline fingerprints captured at Wave 2 Batch 1 Phase 1–2 execution.
BASELINE_FINGERPRINTS = {
    "phase1/summary.json": "80443b3718af686a7cb50550db64e4fed3d7bc91eaba9f817615c662cceb4b20",
    "phase1/financial_change_results.json": "55d447b7863c41c93785da09c038b7bd1f08bfb29bc6b2f5a4831b5a87dca71d",
    "phase1/phase1_full_results.json": "df65a1ad8677c81b6d17e9d622d90c10723dc4237cd241edcd3a7c69bcd92028",
    "phase2/summary.json": "9ba8863a07247fc01909a1d870e1de5c227e481146963e6bcad4e6bd5f1fd0c3",
    "phase2/anomaly_results.json": "c524f1dde3ba57efd9d7be210f3af47802d623d25461630afe7011527e787dc8",
    "phase2/phase2_full_results.json": "6311255e801eab67f3514c7417dd5fa1c76ab6825e12ec6a143f6814a99b4db0",
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _fail(failures: list[str], msg: str) -> None:
    failures.append(msg)


def validate() -> dict:
    failures: list[str] = []
    warnings: list[str] = []
    presence: dict[str, list[str]] = {}

    for phase, files in REQUIRED.items():
        missing = []
        for name in files:
            path = WAVE2_ROOT / phase / name
            if not path.is_file():
                missing.append(name)
                _fail(failures, f"missing {phase}/{name}")
        presence[phase] = missing

    frozen_now = {}
    for folder, name in FINGERPRINT_FILES:
        path = FROZEN_ROOT / folder / name
        if path.is_file():
            frozen_now[f"{folder}/{name}"] = _sha256(path)

    for key, expected in BASELINE_FINGERPRINTS.items():
        actual = frozen_now.get(key)
        if actual != expected:
            _fail(failures, f"frozen Tier A fingerprint drift: {key}")

    # Ensure Wave 2 writes did not land in frozen dirs (presence of wave2 companies).
    for folder in ("phase1", "phase2", "phase3", "phase4", "phase5", "phase6"):
        for probe in ("financial_change_results.json", "anomaly_results.json", "explanations.json", "contribution_analyses.json"):
            path = FROZEN_ROOT / folder / probe
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            for cid in BATCH1_TRACKS:
                # Tier A artefacts must not suddenly include Batch 1 companies.
                if f'"company_id": "{cid}"' in text or f'"ticker": "{cid}"' in text:
                    # Only fail if this looks like a wave2 contamination — Tier A never had these.
                    _fail(failures, f"frozen {folder}/{probe} contains Wave 2 company {cid}")

    company_checks: dict[str, dict] = {}
    if not failures or True:
        p1 = _load(WAVE2_ROOT / "phase1" / "financial_change_results.json")
        p2 = _load(WAVE2_ROOT / "phase2" / "anomaly_results.json")
        p3 = _load(WAVE2_ROOT / "phase3" / "contribution_analyses.json")
        p5 = _load(WAVE2_ROOT / "phase5" / "explanations.json")
        p6 = _load(WAVE2_ROOT / "phase6" / "interpretations.json")
        p5_summary = _load(WAVE2_ROOT / "phase5" / "summary.json")
        p6_summary = _load(WAVE2_ROOT / "phase6" / "summary.json")

        if not p5_summary.get("validation_pass"):
            _fail(failures, "phase5 summary validation_pass is false")
        if not p6_summary.get("validation_pass"):
            _fail(failures, "phase6 summary validation_pass is false")

        changes = p1.get("changes") or []
        anomalies = p2.get("records") or []
        analyses = p3.get("analyses") or []
        explanations = p5.get("explanations") or []
        interpretations = p6.get("interpretations") or []

        for cid, basis in BATCH1_TRACKS.items():
            c_changes = [r for r in changes if r.get("company_id") == cid]
            c_anom = [r for r in anomalies if r.get("company_id") == cid]
            c_exp = [r for r in explanations if r.get("ticker") == cid or r.get("company_id") == cid]
            c_imp = [r for r in interpretations if r.get("ticker") == cid or r.get("company_id") == cid]
            basis_bad = [
                r for r in c_changes + c_anom + c_exp + c_imp if r.get("reporting_basis") != basis
            ]
            class_counts: dict[str, int] = defaultdict(int)
            for r in c_anom:
                class_counts[r.get("classification") or "UNKNOWN"] += 1

            # Evidence honesty: INSUFFICIENT_HISTORY must remain explicit when present.
            insuff = class_counts.get("INSUFFICIENT_HISTORY", 0)
            # Observation refs on change rows
            missing_obs = [
                r
                for r in c_changes
                if not r.get("current_observation_id") or not r.get("previous_observation_id")
            ]
            if missing_obs:
                _fail(failures, f"{cid}: {len(missing_obs)} change rows missing observation ids")

            # Explanations must only cover ANOMALOUS/WATCH
            bad_exp_class = [
                e
                for e in c_exp
                if e.get("anomaly_classification") not in {"ANOMALOUS", "WATCH"}
            ]
            if bad_exp_class:
                _fail(failures, f"{cid}: explanations for non-priority classes={len(bad_exp_class)}")

            # No fabricated causation
            causal_hits = []
            for e in c_exp:
                narr = (e.get("narrative") or "").lower()
                if any(
                    x in narr
                    for x in ("definitively caused", "proves fraud", "accounting fraud")
                ):
                    causal_hits.append(e.get("explanation_id"))
            if causal_hits:
                _fail(failures, f"{cid}: forbidden causal language in explanations")

            if not c_changes:
                _fail(failures, f"{cid}: no phase1 change records")
            if not c_anom:
                _fail(failures, f"{cid}: no phase2 anomaly records")
            if basis_bad:
                _fail(failures, f"{cid}: reporting_basis mismatches vs track {basis}")

            years = sorted({int(r["financial_year"]) for r in c_changes})
            company_checks[cid] = {
                "reporting_basis": basis,
                "phase1_change_rows": len(c_changes),
                "phase2_rows": len(c_anom),
                "phase2_classification_counts": dict(class_counts),
                "insufficient_history_count": insuff,
                "phase3_analyses": sum(1 for a in analyses if a.get("company_id") == cid),
                "phase5_explanations": len(c_exp),
                "phase6_interpretations": len(c_imp),
                "years": years,
                "has_priority_findings": any(
                    class_counts.get(k, 0) > 0 for k in ("ANOMALOUS", "WATCH")
                ),
            }

        # Cross-link: every explanation company must be Batch 1
        for e in explanations:
            if e.get("ticker") not in BATCH1_TRACKS and e.get("company_id") not in BATCH1_TRACKS:
                _fail(failures, f"unexpected explanation company {e.get('ticker')}")

        # Evidence rows reference explanation ids
        from csv import DictReader

        ev_path = WAVE2_ROOT / "phase5" / "explanation_evidence.csv"
        with ev_path.open(encoding="utf-8", newline="") as fh:
            evidence = list(DictReader(fh))
        exp_ids = {e["explanation_id"] for e in explanations}
        orphan_ev = [r for r in evidence if r.get("explanation_id") not in exp_ids]
        if orphan_ev:
            _fail(failures, f"orphan evidence rows={len(orphan_ev)}")

        if int(p5_summary.get("explanations_assembled") or 0) != len(explanations):
            _fail(failures, "phase5 explanations_assembled mismatch")
        if int(p6_summary.get("interpretations_generated") or 0) != len(interpretations):
            _fail(failures, "phase6 interpretations_generated mismatch")

    status = "PASS" if not failures else "FAIL"
    result = {
        "status": status,
        "batch": "batch1_strong_eligible",
        "companies": BATCH1_TRACKS,
        "presence_missing": presence,
        "company_checks": company_checks,
        "frozen_tier_a_fingerprints_match_baseline": all(
            frozen_now.get(k) == v for k, v in BASELINE_FINGERPRINTS.items()
        ),
        "frozen_fingerprints_now": {k: frozen_now[k] for k in BASELINE_FINGERPRINTS if k in frozen_now},
        "failures": failures,
        "warnings": warnings,
        "dossier_lane_enablement_allowed": status == "PASS",
        "artefact_root": str(WAVE2_ROOT),
    }
    out = WAVE2_ROOT / "validation" / "batch1_full_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    result = validate()
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
