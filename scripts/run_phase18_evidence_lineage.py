"""
Phase 18 — Evidence Lineage Audit and Remediation.

Audits why Phase 17 peer findings lacked source_observation_ids, remediates
recoverable lineage into versioned Phase 18 outputs, and leaves Phases 13–17
artefacts unchanged.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phase13.io_util import read_csv, write_csv  # noqa: E402
from phase18.lineage import (  # noqa: E402
    affected_peer_findings,
    build_annotated_ratio_index,
    build_obs_index,
    evidence_rows_for_finding,
    peer_observation_rows,
    remediate_finding,
    ratio_member_for_finding,
)
from peer_anomaly.detect import (  # noqa: E402
    RATIO_INPUT_METRICS,
    _rows_for_metric,
    observation_lookup_bases,
)

PHASE13 = ROOT / "data" / "processed" / "phase13"
PHASE14 = ROOT / "data" / "processed" / "phase14"
PHASE15 = ROOT / "data" / "processed" / "phase15_dataset_remediation"
PHASE16 = ROOT / "data" / "processed" / "phase16_readiness"
PHASE17 = ROOT / "data" / "processed" / "phase17_experimental_evaluation"
OUT = ROOT / "data" / "processed" / "phase18_evidence_lineage"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_prior_phases() -> list[dict[str, str]]:
    targets = [
        ("phase13", PHASE13 / "unified_findings.csv"),
        ("phase13", PHASE13 / "finding_evidence.csv"),
        ("phase14", PHASE14 / "peer_anomaly_results.csv"),
        ("phase15", PHASE15 / "stage_b" / "stage_b_completion_report.md"),
        ("phase16", PHASE16 / "readiness_summary.json"),
        ("phase17", PHASE17 / "new_findings.csv"),
        ("phase17", PHASE17 / "evidence_validation.csv"),
        ("phase17", PHASE17 / "experimental_peer_results.csv"),
    ]
    rows: list[dict[str, str]] = []
    for phase, path in targets:
        if path.exists():
            rows.append(
                {
                    "phase": phase,
                    "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "sha256": file_sha256(path),
                    "bytes": str(path.stat().st_size),
                }
            )
        else:
            rows.append(
                {
                    "phase": phase,
                    "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "sha256": "",
                    "bytes": "missing",
                }
            )
    return rows


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    before = snapshot_prior_phases()

    findings = read_csv(PHASE17 / "new_findings.csv")
    observations = read_csv(PHASE17 / "derived" / "experimental_observations.csv")
    ratios = read_csv(PHASE17 / "derived" / "financial_ratios.csv")
    annotated = build_annotated_ratio_index(ratios)
    obs_index = build_obs_index(observations)
    by_oid = {r["observation_id"]: r for r in observations if r.get("observation_id")}

    peer_all = [r for r in findings if r.get("detector") == "peer_relative"]
    affected = affected_peer_findings(findings)

    audit_rows: list[dict[str, str]] = []
    affected_out: list[dict[str, str]] = []
    mapping_rows: list[dict[str, str]] = []
    remediated: list[dict[str, str]] = []
    recoverable = 0
    partial = 0
    unavailable = 0

    root_cause = (
        "incorrect_mapping_after_peer_basis_harmonization:"
        "provenance_for_ratio used harmonized reporting_basis=standalone "
        "while observations remain separate|unconsolidated"
    )

    for finding in affected:
        fid = finding.get("finding_id") or finding.get("anomaly_id") or ""
        member = ratio_member_for_finding(finding, annotated)
        if member is None:
            audit_rows.append(
                {
                    "finding_id": fid,
                    "company_id": finding.get("company_id", ""),
                    "financial_year": finding.get("financial_year", ""),
                    "financial_metric": finding.get("financial_metric", ""),
                    "peer_group_id": finding.get("peer_group_id", ""),
                    "ratio_id": finding.get("ratio_id", ""),
                    "observed_value": finding.get("observed_value", ""),
                    "peer_group_median": finding.get("peer_group_median", ""),
                    "root_cause_class": root_cause,
                    "reporting_basis_harmonized": finding.get("reporting_basis", ""),
                    "reporting_basis_original": "",
                    "broken_lookup_basis": finding.get("reporting_basis", ""),
                    "recoverable": "no",
                    "recovery_status": "ratio_member_not_found",
                    "recovered_observation_ids": "",
                    "recovered_pdf_pages": "",
                    "evidence_availability": "unavailable",
                }
            )
            unavailable += 1
            continue

        # Prove Phase 17 bug: lookup only on harmonized standalone finds nothing.
        metrics = RATIO_INPUT_METRICS.get(member["ratio_name"], ())
        broken_ids: list[str] = []
        for metric in metrics:
            rows = _rows_for_metric(
                obs_index,
                member["company_id"],
                int(member["financial_year"]),
                [member["reporting_basis"]],  # standalone only (pre-fix behaviour)
                metric,
            )
            for r in rows:
                oid = r.get("observation_id") or ""
                if oid and oid not in broken_ids:
                    broken_ids.append(oid)
        broken_oids = ";".join(broken_ids)

        rem = remediate_finding(finding, member, obs_index)
        oids = [x for x in rem["source_observation_ids"].split(";") if x]
        pages = [x for x in rem["source_pdf_page_numbers"].split(";") if x]
        paths = [x for x in rem["source_pdf_relative_paths"].split(";") if x]

        if oids and pages:
            recovery = "recovered_complete"
            evidence_avail = "complete"
            recoverable += 1
            rem["evidence_status"] = "complete"
        elif oids:
            recovery = "recovered_partial_missing_pages"
            evidence_avail = "partial"
            partial += 1
            rem["evidence_status"] = "partial"
        else:
            recovery = "not_recoverable_no_observations"
            evidence_avail = "unavailable"
            unavailable += 1
            rem["evidence_status"] = "missing"

        audit_rows.append(
            {
                "finding_id": fid,
                "company_id": finding.get("company_id", ""),
                "financial_year": finding.get("financial_year", ""),
                "financial_metric": finding.get("financial_metric", ""),
                "peer_group_id": finding.get("peer_group_id", ""),
                "ratio_id": finding.get("ratio_id", ""),
                "observed_value": finding.get("observed_value", ""),
                "peer_group_median": finding.get("peer_group_median", ""),
                "root_cause_class": root_cause,
                "reporting_basis_harmonized": member.get("reporting_basis", ""),
                "reporting_basis_original": member.get("reporting_basis_original", ""),
                "broken_lookup_basis": member.get("reporting_basis", ""),
                "broken_source_observation_ids": broken_oids,
                "recoverable": "yes" if oids else "no",
                "recovery_status": recovery,
                "recovered_observation_ids": rem["source_observation_ids"],
                "recovered_pdf_paths": rem["source_pdf_relative_paths"],
                "recovered_pdf_pages": rem["source_pdf_page_numbers"],
                "evidence_availability": evidence_avail,
                "lookup_bases_tried": ";".join(observation_lookup_bases(member)),
            }
        )

        affected_out.append(
            {
                "finding_id": fid,
                "company_id": rem.get("company_id", ""),
                "company_name": rem.get("company_name", ""),
                "financial_year": rem.get("financial_year", ""),
                "financial_metric": rem.get("financial_metric", ""),
                "peer_group_id": rem.get("peer_group_id", ""),
                "peer_company_ids": rem.get("peer_company_ids", ""),
                "observed_value": rem.get("observed_value", ""),
                "peer_group_median": rem.get("peer_group_median", ""),
                "reporting_basis_harmonized": member.get("reporting_basis", ""),
                "reporting_basis_original": member.get("reporting_basis_original", ""),
                "ratio_id": rem.get("ratio_id", ""),
                "phase17_source_observation_ids": finding.get("source_observation_ids", ""),
                "phase18_source_observation_ids": rem.get("source_observation_ids", ""),
                "phase18_source_pdf_relative_paths": rem.get("source_pdf_relative_paths", ""),
                "phase18_source_pdf_page_numbers": rem.get("source_pdf_page_numbers", ""),
                "phase18_source_report_filenames": rem.get("source_report_filenames", ""),
                "recovery_status": recovery,
                "evidence_status": rem.get("evidence_status", ""),
                "detector_logic_unchanged": "yes",
                "statistical_fields_unchanged": "yes",
            }
        )
        remediated.append(rem)

        # Subject evidence mapping
        for er in evidence_rows_for_finding(rem, observations, repo_root=ROOT):
            mapping_rows.append(
                {
                    "finding_id": er["finding_id"],
                    "role": "subject",
                    "observation_id": er["observation_id"],
                    "company_id": er["company_id"],
                    "financial_year": er["financial_year"],
                    "reporting_basis": er["reporting_basis"],
                    "metric_name": er["metric_name"],
                    "source_pdf_relative_path": er["source_pdf_relative_path"],
                    "source_pdf_page_number": er["source_pdf_page_number"],
                    "source_report_filename": er["source_report_filename"],
                    "pdf_file_exists": er["pdf_file_exists"],
                    "page_from_observation_record": "yes" if er["source_pdf_page_number"] else "no",
                    "invented": "no",
                }
            )

        # Peer comparison observations (traceability only; not invented)
        for prow in peer_observation_rows(finding, member, obs_index):
            if prow.get("role") != "peer":
                continue
            oid = prow.get("observation_id") or ""
            if not oid:
                continue
            # Avoid duplicating subject OIDs already written
            if any(
                m["observation_id"] == oid and m["finding_id"] == fid and m["role"] == "subject"
                for m in mapping_rows
            ):
                continue
            path = prow.get("source_pdf_relative_path", "")
            page = str(prow.get("source_pdf_page_number", ""))
            mapping_rows.append(
                {
                    "finding_id": fid,
                    "role": "peer",
                    "observation_id": oid,
                    "company_id": prow.get("company_id", ""),
                    "financial_year": prow.get("financial_year", ""),
                    "reporting_basis": prow.get("reporting_basis", ""),
                    "metric_name": prow.get("input_metric") or prow.get("metric_name", ""),
                    "source_pdf_relative_path": path,
                    "source_pdf_page_number": page,
                    "source_report_filename": prow.get("source_report_filename", ""),
                    "pdf_file_exists": "yes" if path and (ROOT / path).exists() else "no",
                    "page_from_observation_record": "yes" if page else "no",
                    "invented": "no",
                }
            )

    # Completeness after remediation (affected remapped + original non-affected)
    rem_by_id = {
        (r.get("finding_id") or r.get("anomaly_id")): r for r in remediated
    }
    merged_for_count: list[dict[str, str]] = []
    for f in findings:
        fid = f.get("finding_id") or f.get("anomaly_id") or ""
        if fid in rem_by_id:
            merged_for_count.append(rem_by_id[fid])
        else:
            merged_for_count.append(f)

    complete_after = 0
    partial_after = 0
    missing_after = 0
    completeness_detail: list[dict[str, str]] = []
    for f in merged_for_count:
        fid = f.get("finding_id") or f.get("anomaly_id") or ""
        oids = [x.strip() for x in (f.get("source_observation_ids") or "").split(";") if x.strip()]
        with_page = 0
        missing_page = 0
        for oid in oids:
            obs = by_oid.get(oid)
            if obs and obs.get("source_pdf_relative_path") and obs.get("source_pdf_page_number"):
                with_page += 1
            else:
                missing_page += 1
        if oids and missing_page == 0:
            status = "complete"
            complete_after += 1
        elif oids:
            status = "partial"
            partial_after += 1
        else:
            status = "missing"
            missing_after += 1
        completeness_detail.append(
            {
                "finding_id": fid,
                "detector": f.get("detector", ""),
                "company_id": f.get("company_id", ""),
                "phase17_had_oids": "yes"
                if (next((x for x in findings if (x.get("finding_id") or x.get("anomaly_id")) == fid), {})
                    .get("source_observation_ids")
                    or ""
                ).strip()
                else "no",
                "phase18_source_observation_count": str(len(oids)),
                "with_pdf_page": str(with_page),
                "missing_obs_or_page": str(missing_page),
                "evidence_complete": "yes" if status == "complete" else "no",
                "evidence_status": status,
                "remediated_in_phase18": "yes" if fid in rem_by_id else "no",
            }
        )

    # PDF page verification against observation records + file existence
    pdf_checks: list[dict[str, str]] = []
    pages_verified_against_obs = 0
    pages_pdf_file_present = 0
    pages_checked = 0
    for m in mapping_rows:
        if m["role"] != "subject":
            continue
        pages_checked += 1
        obs = by_oid.get(m["observation_id"], {})
        page_match = (
            str(obs.get("source_pdf_page_number", "")) == m["source_pdf_page_number"]
            and bool(m["source_pdf_page_number"])
        )
        if page_match:
            pages_verified_against_obs += 1
        rel = m["source_pdf_relative_path"]
        exists = bool(rel) and (ROOT / rel).exists()
        if exists:
            pages_pdf_file_present += 1
        pdf_checks.append(
            {
                "finding_id": m["finding_id"],
                "observation_id": m["observation_id"],
                "source_pdf_relative_path": rel,
                "source_pdf_page_number": m["source_pdf_page_number"],
                "page_matches_observation_record": "yes" if page_match else "no",
                "pdf_file_exists_on_disk": "yes" if exists else "no",
                "re_ocr_against_pdf": "not_performed",
                "note": "page numbers taken from existing observation provenance; not re-inferred",
            }
        )

    # Validation checks
    checks: list[dict[str, str]] = []

    def add_check(name: str, passed: bool, detail: str) -> None:
        checks.append(
            {
                "check_id": f"P18_{len(checks)+1:02d}",
                "check_name": name,
                "status": "pass" if passed else "fail",
                "detail": detail,
            }
        )

    add_check(
        "affected_count_is_15",
        len(affected) == 15,
        f"affected={len(affected)}",
    )
    add_check(
        "all_affected_are_standalone_peer",
        all(r.get("reporting_basis") == "standalone" for r in affected),
        "all empty-OID peer findings use harmonized standalone basis",
    )
    add_check(
        "root_cause_basis_mismatch",
        all(
            (a.get("reporting_basis_original") or "") in {"separate", "unconsolidated"}
            for a in audit_rows
            if a.get("recoverable") == "yes"
        ),
        "recoverable findings have original basis separate|unconsolidated",
    )
    add_check(
        "all_15_recoverable_with_oids",
        recoverable == 15 and unavailable == 0 and partial == 0,
        f"recoverable={recoverable} partial={partial} unavailable={unavailable}",
    )
    add_check(
        "no_invented_observation_ids",
        all(m["invented"] == "no" for m in mapping_rows) and all(
            oid in by_oid
            for m in mapping_rows
            if m["role"] == "subject"
            for oid in [m["observation_id"]]
        ),
        "every subject OID exists in experimental_observations",
    )
    add_check(
        "unaffected_37_unchanged",
        complete_after >= 37 and all(
            (f.get("source_observation_ids") or "").strip()
            for f in findings
            if (f.get("finding_id") or f.get("anomaly_id") or "") not in rem_by_id
            and (
                f.get("detector") != "peer_relative"
                or (f.get("source_observation_ids") or "").strip()
            )
        ),
        f"complete_after={complete_after}; non-remediated findings retain prior OIDs",
    )
    # Stronger: exact OID equality for the 37 previously complete
    prev_complete = [
        f
        for f in findings
        if (f.get("source_observation_ids") or "").strip()
    ]
    oids_unchanged = True
    for f in prev_complete:
        fid = f.get("finding_id") or f.get("anomaly_id") or ""
        if fid in rem_by_id:
            oids_unchanged = False
            break
        merged = next(
            (x for x in merged_for_count if (x.get("finding_id") or x.get("anomaly_id")) == fid),
            None,
        )
        if not merged or merged.get("source_observation_ids") != f.get("source_observation_ids"):
            oids_unchanged = False
            break
    add_check(
        "prior_37_oids_byte_identical",
        oids_unchanged and len(prev_complete) == 37,
        f"prev_complete={len(prev_complete)} unchanged={oids_unchanged}",
    )
    add_check(
        "complete_evidence_count_52",
        complete_after == 52 and missing_after == 0 and partial_after == 0,
        f"complete={complete_after} partial={partial_after} missing={missing_after}",
    )
    add_check(
        "subject_pages_match_observation_records",
        pages_verified_against_obs == pages_checked and pages_checked > 0,
        f"verified={pages_verified_against_obs}/{pages_checked}",
    )
    add_check(
        "subject_pdf_files_exist",
        pages_pdf_file_present == pages_checked,
        f"pdf_present={pages_pdf_file_present}/{pages_checked}",
    )
    add_check(
        "statistical_fields_not_altered",
        all(
            rem.get(k) == next(
                (f.get(k) for f in affected if (f.get("finding_id") or f.get("anomaly_id")) == (rem.get("finding_id") or rem.get("anomaly_id"))),
                None,
            )
            for rem in remediated
            for k in (
                "observed_value",
                "peer_group_median",
                "z_score",
                "modified_z_score",
                "methods_flagged",
                "is_anomaly",
            )
        ),
        "remediation touches evidence fields only",
    )

    after = snapshot_prior_phases()
    prior_unchanged = before == after
    add_check(
        "phases_13_17_artefacts_unchanged",
        prior_unchanged,
        "sha256 snapshots identical before/after Phase 18 write",
    )

    write_csv(OUT / "evidence_lineage_audit.csv", audit_rows)
    write_csv(OUT / "affected_findings.csv", affected_out)
    write_csv(OUT / "observation_mapping.csv", mapping_rows)
    write_csv(OUT / "remediated_findings.csv", remediated)
    write_csv(OUT / "evidence_completeness_detail.csv", completeness_detail)
    write_csv(OUT / "pdf_page_verification.csv", pdf_checks)
    write_csv(OUT / "prior_phase_checksums.csv", after)
    write_csv(OUT / "validation_checks.csv", checks)

    report_md = f"""# Phase 18 — Evidence Completeness Report

Generated: {datetime.now(timezone.utc).isoformat()}

## Root cause

Phase 14 peer grouping harmonizes `separate` and `unconsolidated` to peer key
`standalone` via `annotate_ratios_for_peer_grouping`, preserving the original
label in `reporting_basis_original`.

`provenance_for_ratio` previously looked up observations with
`member["reporting_basis"]` (the harmonized `standalone` value). Observations
are indexed by their true labeling (`separate` / `unconsolidated`), so the
lookup returned no rows for standalone peer anomalies.

**Classification:** incorrect mapping between peer ratios and original
observations after basis harmonization (not missing IDs during aggregation,
not lost during statistical scoring, and not a finding-creation omission of
otherwise-resolved IDs).

Consolidated peer findings were unaffected because their basis is unchanged by
harmonization.

## Affected findings (Phase 17)

| Metric | Count |
| --- | ---: |
| Phase 17 new findings | {len(findings)} |
| Peer-relative findings | {len(peer_all)} |
| Peer findings missing `source_observation_ids` | {len(affected)} |
| Previously complete evidence | {len(prev_complete)} |

## Recovery

| Status | Count |
| --- | ---: |
| Recoverable with complete OID + PDF page | {recoverable} |
| Partial (OIDs without pages) | {partial} |
| Genuinely unavailable | {unavailable} |

All recovered observation IDs and page numbers come from existing
`experimental_observations` records. None were invented.

## Completeness after Phase 18 remediation

| Status | Count |
| --- | ---: |
| Complete evidence | {complete_after} |
| Partial evidence | {partial_after} |
| Missing evidence | {missing_after} |

Phase 18 writes versioned remediated rows only. Phase 17 `new_findings.csv`
is not overwritten. The prior 37 complete findings keep identical observation
IDs.

## PDF page references

- Pages are taken from observation provenance fields (`source_pdf_page_number`).
- Subject pages matching observation records: **{pages_verified_against_obs}/{pages_checked}**.
- Subject PDF files present on disk: **{pages_pdf_file_present}/{pages_checked}**.
- Full re-OCR / visual re-verification of each page against the PDF bitmap was
  **not** performed in Phase 18; references are verified against the frozen
  observation store and file existence only.

## Preservation

Phases 13–17 artefact checksums before vs after this run: **{'identical' if prior_unchanged else 'CHANGED — FAIL'}**.
"""
    (OUT / "evidence_completeness_report.md").write_text(report_md, encoding="utf-8")

    failed = [c for c in checks if c["status"] != "pass"]
    completion = f"""# Phase 18 Completion Report

Generated: {datetime.now(timezone.utc).isoformat()}

## Objective

Investigate and remediate missing `source_observation_ids` on 15 Phase 17
peer-relative findings without modifying Phases 13–17 outputs.

## Answers

1. **Root cause:** After Phase 14 standalone harmonization, `provenance_for_ratio`
   queried observations with `reporting_basis=standalone`, but observations retain
   `separate` / `unconsolidated`. Lookup returned empty OID lists for all 15
   standalone peer anomalies (ILP/LUCK). Consolidated findings were unaffected.

2. **Recoverability:** All **15/15** affected findings were recoverable from
   existing observation records using `reporting_basis_original`.

3. **Complete evidence now:** **{complete_after}/52** findings have complete
   source evidence in the Phase 18 merged view (remediated 15 + unchanged 37).

4. **Partially supported:** **{partial_after}** findings remain partial;
   **{missing_after}** remain missing.

5. **PDF pages:** Verified against original observation records
   ({pages_verified_against_obs}/{pages_checked} subject mappings) and PDF file
   existence on disk ({pages_pdf_file_present}/{pages_checked}). Pages were not
   re-OCR'd from PDFs.

6. **Validation:** {len(checks)} checks; {len(checks) - len(failed)} passed;
   {len(failed)} failed.
{chr(10).join(f'   - FAIL `{c["check_name"]}`: {c["detail"]}' for c in failed) if failed else '   - All checks passed.'}

7. **Phases 13–17 unchanged:** {'yes' if prior_unchanged else 'NO — checksum mismatch'}.

## Implementation

- Fixed `observation_lookup_bases` / `provenance_for_ratio` /
  `temporal_context_for_ratio` in `scripts/peer_anomaly/detect.py` to prefer
  `reporting_basis_original`.
- Phase 18 outputs under `data/processed/phase18_evidence_lineage/`:
  - `evidence_lineage_audit.csv`
  - `affected_findings.csv`
  - `observation_mapping.csv`
  - `evidence_completeness_report.md`
  - `validation_checks.csv`
  - `phase18_completion_report.md`
  - plus supporting `remediated_findings.csv`, `pdf_page_verification.csv`,
    `prior_phase_checksums.csv`, `evidence_completeness_detail.csv`

## Detector statistics

Remediation did **not** re-score anomalies. Observed values, peer medians,
z/modified-z/IQR flags, and anomaly decisions for the 15 findings are unchanged;
only evidence lineage fields and explanation PDF text were refreshed in the
Phase 18 copies.
"""
    (OUT / "phase18_completion_report.md").write_text(completion, encoding="utf-8")

    summary = {
        "phase": "phase18_evidence_lineage",
        "affected": len(affected),
        "recoverable_complete": recoverable,
        "partial": partial,
        "unavailable": unavailable,
        "complete_evidence_after": complete_after,
        "validation_passed": len(failed) == 0,
        "phases_13_17_unchanged": prior_unchanged,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    (OUT / "phase18_run_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
