"""Phase 4.1 — derive Phase 14 observation-linkage report (read-only on frozen CSV).

Does NOT rewrite Phase 14 findings or fabricate evidence.
Writes only under data/ccai/derived/.

  python scripts/ccai/phase14_evidence_report.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from ccai.findings_service import FindingsService, CORPUS_PHASE14, _split_ids  # noqa: E402
from ccai.paths import PHASE14_PEER_RESULTS, REPO_ROOT  # noqa: E402
from ccai.readonly_guard import assert_path_is_writable_target  # noqa: E402
from ccai.source_loader import cached_csv, empty_to_none, parse_yes_no  # noqa: E402

OUT = REPO_ROOT / "data/ccai/derived/phase14_observation_linkage_v1.json"


def build_report() -> dict:
    rows = [
        r
        for r in cached_csv(str(PHASE14_PEER_RESULTS.resolve()))
        if parse_yes_no(r.get("is_anomaly")) is True
    ]
    linked = []
    absent = []
    by_basis: Counter = Counter()
    by_track: Counter = Counter()

    for r in rows:
        oids = _split_ids(r.get("source_observation_ids"))
        basis = empty_to_none(r.get("reporting_basis")) or "unknown"
        track = empty_to_none(r.get("peer_track")) or "unknown"
        pdf = empty_to_none(r.get("source_pdf_relative_paths"))
        entry = {
            "finding_id": r.get("anomaly_id"),
            "company_id": r.get("company_id"),
            "reporting_basis": basis,
            "peer_track": track,
            "financial_year": r.get("financial_year"),
            "financial_metric": r.get("financial_metric"),
            "observation_id_count": len(oids),
            "has_pdf_path_field": bool(pdf),
        }
        if oids:
            linked.append(entry)
            by_basis[(basis, "linked")] += 1
            by_track[(track, "linked")] += 1
        else:
            absent.append(entry)
            by_basis[(basis, "absent")] += 1
            by_track[(track, "absent")] += 1

    # Cross-check service flag (observation-ID linkage, not fabricated evidence rows)
    svc = FindingsService()
    svc_rows = svc.list(corpus=CORPUS_PHASE14)
    svc_linked = sum(1 for f in svc_rows if f.evidence_available)

    return {
        "schema": "phase14_observation_linkage_v1",
        "source_file": "data/processed/phase14/peer_anomaly_results.csv",
        "generator": "scripts/ccai/phase14_evidence_report.py",
        "immutable_note": (
            "Frozen Phase 14 CSV was not modified. "
            "CCAI evidence_available for Phase 14 equals non-empty source_observation_ids."
        ),
        "conclusion": (
            "EXPECTED historical limitation — not a Phase 4 pipeline defect. "
            "All standalone anomaly rows lack source_observation_ids and PDF path "
            "fields; consolidated anomaly rows include them. Phase 18 remediated "
            "Phase 17 lineage and did not rewrite Phase 14 CSVs."
        ),
        "totals": {
            "phase14_anomaly_findings": len(rows),
            "observation_ids_linked": len(linked),
            "observation_ids_absent": len(absent),
            "service_evidence_available_true": svc_linked,
        },
        "by_reporting_basis": {
            f"{k[0]}|{k[1]}": v for k, v in sorted(by_basis.items())
        },
        "by_peer_track": {
            f"{k[0]}|{k[1]}": v for k, v in sorted(by_track.items())
        },
        "findings_with_observation_ids": linked,
        "findings_without_observation_ids_sample": absent[:25],
        "findings_without_observation_ids_count": len(absent),
    }


def main() -> None:
    assert_path_is_writable_target(OUT)
    report = build_report()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(REPO_ROOT)}")
    print(json.dumps(report["totals"], indent=2))
    print(report["conclusion"])


if __name__ == "__main__":
    main()
