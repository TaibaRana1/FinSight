"""
Evidence lineage helpers for Phase 18.

Root cause addressed: Phase 14 peer-basis harmonization rewrites
reporting_basis to ``standalone`` while observations retain
``separate`` / ``unconsolidated``. Provenance lookup must use
``reporting_basis_original``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from peer_anomaly.detect import (
    RATIO_INPUT_METRICS,
    index_observations,
    observation_lookup_bases,
    provenance_for_ratio,
)
from peer_anomaly.explain import build_explanation
from phase14.basis import annotate_ratios_for_peer_grouping


def parse_float(value: str | float | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def affected_peer_findings(findings: list[dict[str, str]]) -> list[dict[str, str]]:
    """Peer findings with empty source_observation_ids."""
    out: list[dict[str, str]] = []
    for row in findings:
        if row.get("detector") != "peer_relative":
            continue
        if (row.get("source_observation_ids") or "").strip():
            continue
        out.append(row)
    return out


def ratio_member_for_finding(
    finding: dict[str, str],
    annotated_ratios: list[dict[str, str]],
) -> dict[str, Any] | None:
    rid = (finding.get("ratio_id") or "").strip()
    if rid:
        for row in annotated_ratios:
            if row.get("ratio_id") == rid:
                return row
    # Fallback: company / year / ratio_name under standalone-harmonized rows.
    company = finding.get("company_id")
    year = str(finding.get("financial_year") or "")
    metric = finding.get("financial_metric") or finding.get("ratio_name")
    for row in annotated_ratios:
        if (
            row.get("company_id") == company
            and str(row.get("financial_year") or "") == year
            and row.get("ratio_name") == metric
            and row.get("reporting_basis") == "standalone"
        ):
            return row
    return None


def peer_observation_rows(
    finding: dict[str, str],
    member: dict[str, Any],
    obs_index: dict[tuple[str, int, str, str], list[dict[str, str]]],
) -> list[dict[str, str]]:
    """Subject + peer-group member observations for the finding's input metrics."""
    metrics = RATIO_INPUT_METRICS.get(member["ratio_name"], ())
    year = int(member["financial_year"])
    peer_ids = [
        x.strip()
        for x in (finding.get("peer_company_ids") or "").split(";")
        if x.strip()
    ]
    companies = [member["company_id"]] + [c for c in peer_ids if c != member["company_id"]]
    rows: list[dict[str, str]] = []
    for company in companies:
        # Prefer subject's original basis; for peers, try standalone variants.
        if company == member["company_id"]:
            bases = observation_lookup_bases(member)
        else:
            bases = ["separate", "unconsolidated", "standalone", "consolidated"]
            # Prefer peer's own original if present on comparison rows later; default order OK.
        for metric in metrics:
            for basis in bases:
                hits = obs_index.get((company, year, basis, metric), [])
                if hits:
                    for h in hits:
                        rows.append(
                            {
                                **{k: str(h.get(k, "")) for k in h},
                                "mapped_for_finding_id": finding.get("finding_id")
                                or finding.get("anomaly_id")
                                or "",
                                "role": "subject" if company == member["company_id"] else "peer",
                                "lookup_basis_used": basis,
                                "input_metric": metric,
                            }
                        )
                    break
    return rows


def remediate_finding(
    finding: dict[str, str],
    member: dict[str, Any],
    obs_index: dict[tuple[str, int, str, str], list[dict[str, str]]],
) -> dict[str, str]:
    """Return a Phase-18 versioned copy of the finding with recovered provenance."""
    prov = provenance_for_ratio(member, obs_index)
    rem = dict(finding)
    rem["source_observation_ids"] = prov["source_observation_ids"]
    rem["source_pdf_relative_paths"] = prov["source_pdf_relative_paths"]
    rem["source_pdf_page_numbers"] = prov["source_pdf_page_numbers"]
    rem["source_report_filenames"] = prov["source_report_filenames"]
    rem["reporting_basis_original"] = member.get("reporting_basis_original") or ""
    rem["peer_basis_key"] = finding.get("peer_basis_key") or finding.get("reporting_basis") or ""
    rem["lineage_remediation"] = "phase18_reporting_basis_original_lookup"
    rem["phase"] = "phase18"
    rem["evidence_status"] = (
        "complete" if prov["source_observation_ids"] and prov["source_pdf_page_numbers"] else "partial"
        if prov["source_observation_ids"]
        else "missing"
    )

    # Refresh explanation text so PDF fields are no longer "unavailable".
    methods = [
        x.strip()
        for x in (finding.get("methods_flagged") or "").split(";")
        if x.strip() and x.strip() != "none"
    ]
    peer_ids = [
        x.strip() for x in (finding.get("peer_company_ids") or "").split(";") if x.strip()
    ]
    observed = parse_float(finding.get("observed_value"))
    peer_median = parse_float(finding.get("peer_group_median"))
    peer_mean = parse_float(finding.get("peer_group_mean"))
    deviation = parse_float(finding.get("deviation_signed"))
    peer_size = int(float(finding.get("peer_group_size") or 0) or 0)
    if observed is not None and peer_median is not None and peer_mean is not None and deviation is not None:
        rem["explanation"] = build_explanation(
            company_name=finding.get("company_name") or finding.get("company_id") or "",
            company_id=finding.get("company_id") or "",
            ratio_name=finding.get("financial_metric") or member.get("ratio_name") or "",
            observed_value=observed,
            peer_median=peer_median,
            peer_mean=peer_mean,
            peer_size=peer_size,
            direction=finding.get("anomaly_direction") or "",
            deviation=deviation,
            methods_flagged=methods,
            peer_company_ids=peer_ids,
            provenance=prov,
            detection_status=finding.get("detection_status") or "anomaly",
        )
    return rem


def evidence_rows_for_finding(
    finding: dict[str, str],
    observations: list[dict[str, str]],
    *,
    repo_root: Path | None = None,
) -> list[dict[str, str]]:
    """Expand source_observation_ids into per-observation evidence rows."""
    oid_set = {
        x.strip()
        for x in (finding.get("source_observation_ids") or "").split(";")
        if x.strip()
    }
    by_id = {
        r["observation_id"]: r
        for r in observations
        if r.get("observation_id")
    }
    root = repo_root or Path.cwd()
    rows: list[dict[str, str]] = []
    fid = finding.get("finding_id") or finding.get("anomaly_id") or ""
    for oid in sorted(oid_set):
        obs = by_id.get(oid, {})
        path = obs.get("source_pdf_relative_path", "")
        page = str(obs.get("source_pdf_page_number", ""))
        exists = bool(path) and (root / path).exists()
        rows.append(
            {
                "finding_id": fid,
                "observation_id": oid,
                "company_id": obs.get("company_id", finding.get("company_id", "")),
                "financial_year": obs.get("financial_year", finding.get("financial_year", "")),
                "reporting_basis": obs.get("reporting_basis", ""),
                "metric_name": obs.get("metric_name") or obs.get("standardized_metric_name") or "",
                "source_pdf_relative_path": path,
                "source_pdf_page_number": page,
                "source_report_filename": obs.get("source_report_filename", ""),
                "pdf_file_exists": "yes" if exists else "no" if path else "no_path",
                "evidence_complete": "yes" if path and page else "no",
            }
        )
    return rows


def build_annotated_ratio_index(
    ratio_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    return annotate_ratios_for_peer_grouping(ratio_rows)


def build_obs_index(
    observations: list[dict[str, str]],
) -> dict[tuple[str, int, str, str], list[dict[str, str]]]:
    return index_observations(observations)
