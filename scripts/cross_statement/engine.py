"""Orchestrate Phase 8 cross-statement inconsistency detection."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from cross_statement.explain import build_explanation
from cross_statement.rules import EVALUATORS, RULES, parse_float


def index_current_observations(
    observations: list[dict[str, str]],
) -> dict[tuple[str, int, str], dict[str, dict[str, str]]]:
    """
    (company_id, year, reporting_basis) -> metric_name -> observation row
    Prefers available rows; keeps first available if duplicates.
    """
    out: dict[tuple[str, int, str], dict[str, dict[str, str]]] = defaultdict(dict)
    for row in observations:
        if row.get("period_designation") != "current":
            continue
        if row.get("currency") != "PKR":
            continue
        if row.get("availability_status") != "available":
            continue
        key = (row["company_id"], int(row["financial_year"]), row["reporting_basis"])
        metric = row["metric_name"]
        if metric not in out[key]:
            out[key][metric] = row
        else:
            # Prefer higher extraction confidence
            try:
                if float(row.get("extraction_confidence") or 0) > float(
                    out[key][metric].get("extraction_confidence") or 0
                ):
                    out[key][metric] = row
            except ValueError:
                pass
    return out


def metric_values(bucket: dict[str, dict[str, str]], names: tuple[str, ...]) -> dict[str, float | None]:
    vals: dict[str, float | None] = {}
    for name in names:
        row = bucket.get(name)
        vals[name] = parse_float(row.get("analysis_value_pkr")) if row else None
    return vals


def provenance_map(
    bucket: dict[str, dict[str, str]], names: list[str]
) -> dict[str, dict[str, str]]:
    prov: dict[str, dict[str, str]] = {}
    for name in names:
        row = bucket.get(name)
        if not row:
            continue
        prov[name] = {
            "observation_id": row.get("observation_id", ""),
            "source_pdf_relative_path": row.get("source_pdf_relative_path", ""),
            "source_pdf_page_number": str(row.get("source_pdf_page_number", "")),
            "source_report_filename": row.get("source_report_filename", ""),
            "statement_type": row.get("statement_type", ""),
            "original_reported_label": row.get("original_reported_label", ""),
            "analysis_value_pkr": row.get("analysis_value_pkr", ""),
        }
    return prov


def fmt_num(value: Any) -> str:
    if value is None:
        return ""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{v:.8f}".rstrip("0").rstrip(".")


def run_detection(observations: list[dict[str, str]]) -> dict[str, Any]:
    indexed = index_current_observations(observations)
    results: list[dict[str, str]] = []
    comparison_rows: list[dict[str, str]] = []
    exclusions: list[dict[str, str]] = []
    seq = 0

    keys = sorted(indexed.keys(), key=lambda k: (k[0], k[1], k[2]))
    for company_id, year, basis in keys:
        bucket = indexed[(company_id, year, basis)]
        sample = next(iter(bucket.values()))
        prior_bucket = indexed.get((company_id, year - 1, basis), {})

        for rule in RULES:
            needed = list(rule.required_metrics) + list(rule.optional_metrics)
            values = metric_values(bucket, tuple(needed))
            prior_vals = metric_values(prior_bucket, tuple(needed)) if prior_bucket else {m: None for m in needed}

            missing_required = [m for m in rule.required_metrics if values.get(m) is None]
            available = [m for m in needed if values.get(m) is not None]

            comparison_id = f"{company_id}|{year}|{basis}|{rule.rule_id}"
            comparison_rows.append(
                {
                    "comparison_id": comparison_id,
                    "company_id": company_id,
                    "company_name": sample.get("company_name", ""),
                    "sector": sample.get("sector", ""),
                    "peer_sector": sample.get("peer_sector", ""),
                    "financial_year": str(year),
                    "reporting_basis": basis,
                    "rule_id": rule.rule_id,
                    "rule_name": rule.rule_name,
                    "required_metrics": ";".join(rule.required_metrics),
                    "optional_metrics": ";".join(rule.optional_metrics),
                    "available_metrics": ";".join(available),
                    "missing_required_metrics": ";".join(missing_required),
                    "has_prior_year_same_basis": "yes" if prior_bucket else "no",
                    "comparability_status": "comparable_current_pkr_basis_matched",
                    "formula_or_logic": rule.description,
                }
            )

            # Missing required metrics => insufficient (R5 now requires capex+assets)
            if missing_required:
                exclusions.append(
                    {
                        "exclusion_id": f"EXCL_{comparison_id}",
                        "company_id": company_id,
                        "financial_year": str(year),
                        "reporting_basis": basis,
                        "rule_id": rule.rule_id,
                        "exclusion_reason": "missing_required_metrics:" + ",".join(missing_required),
                        "missing_inputs": ";".join(missing_required),
                    }
                )
                # Still emit a result row as insufficient_evidence / not_evaluated
                status = "insufficient_evidence"
                severity = "none"
                direction = "none"
                condition = "missing_required_metrics"
                detail = {m: values.get(m) for m in needed}
                evidence = "insufficient"
                eval_out = {
                    "status": status,
                    "severity": severity,
                    "direction": direction,
                    "condition": condition,
                    "detail": detail,
                    "evidence_completeness": evidence,
                }
            else:
                ctx = {
                    "values": values,
                    "prior": prior_vals,
                    "company_id": company_id,
                    "year": year,
                    "basis": basis,
                }
                eval_out = EVALUATORS[rule.rule_id](ctx)

            prov = provenance_map(bucket, available)
            metrics_for_explain = [m for m in rule.required_metrics if m in prov] or available
            explanation, recommendation = build_explanation(
                rule_id=rule.rule_id,
                rule_name=rule.rule_name,
                company_name=sample.get("company_name", company_id),
                company_id=company_id,
                year=year,
                status=eval_out["status"],
                direction=eval_out["direction"],
                condition=eval_out["condition"],
                detail=eval_out.get("detail") or {},
                provenance=prov,
                metrics_used=metrics_for_explain,
            )

            seq += 1
            detail = eval_out.get("detail") or {}
            # Flatten selected calculated fields
            calc_bits = []
            for k, v in detail.items():
                if k.endswith("_status"):
                    continue
                if isinstance(v, (int, float)) or v is None:
                    calc_bits.append(f"{k}={fmt_num(v)}")
            source_ids = ";".join(
                sorted(
                    {
                        prov[m]["observation_id"]
                        for m in prov
                        if prov[m].get("observation_id")
                    }
                )
            )
            paths = ";".join(sorted({prov[m]["source_pdf_relative_path"] for m in prov}))
            pages = ";".join(
                f"{m}:{prov[m]['source_pdf_page_number']}" for m in sorted(prov.keys())
            )
            files = ";".join(sorted({prov[m]["source_report_filename"] for m in prov}))
            values_text = ";".join(
                f"{m}={fmt_num(values.get(m))}" for m in needed if values.get(m) is not None
            )
            prior_text = ";".join(
                f"{m}={fmt_num(prior_vals.get(m))}"
                for m in needed
                if prior_vals.get(m) is not None
            )

            hist_coverage = "sufficient_prior_year" if prior_bucket else "no_prior_year_same_basis"

            results.append(
                {
                    "anomaly_id": f"CS_{seq:05d}_{company_id}_{year}_{basis}_{rule.rule_id}",
                    "company_id": company_id,
                    "company_name": sample.get("company_name", ""),
                    "sector": sample.get("sector", ""),
                    "peer_sector": sample.get("peer_sector", ""),
                    "financial_year": str(year),
                    "rule_id": rule.rule_id,
                    "rule_name": rule.rule_name,
                    "statement_relationships": rule.statements,
                    "relevant_metric_names": ";".join(needed),
                    "observed_financial_values": values_text,
                    "historical_comparison_values": prior_text,
                    "calculated_growth_rates_and_ratios": ";".join(calc_bits),
                    "detection_condition": eval_out["condition"],
                    "direction_of_deviation": eval_out["direction"],
                    "severity": eval_out["severity"],
                    "evidence_completeness": eval_out["evidence_completeness"],
                    "detection_status": eval_out["status"],
                    "reporting_basis": basis,
                    "currency": "PKR",
                    "period_designation": "current",
                    "historical_coverage": hist_coverage,
                    "source_observation_ids": source_ids,
                    "source_report_filenames": files,
                    "source_pdf_relative_paths": paths,
                    "source_pdf_page_references": pages,
                    "explanation": explanation,
                    "investigation_recommendation": recommendation,
                    "phase7_context_note": (
                        "Phase 7 peer-relative scores kept separate; not merged into Phase 8 rule scores"
                    ),
                    "experiment": "real_company_cross_statement",
                }
            )

    summary = build_summary(results, exclusions, keys)
    return {
        "results": results,
        "comparison_rows": comparison_rows,
        "exclusions": exclusions,
        "summary_rows": summary,
        "indexed_keys": keys,
    }


def build_summary(
    results: list[dict[str, str]],
    exclusions: list[dict[str, str]],
    keys: list[tuple[str, int, str]],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(metric: str, value: str, detail: str = "") -> None:
        rows.append(
            {
                "summary_id": f"SUM_{len(rows)+1:04d}",
                "metric": metric,
                "value": value,
                "detail": detail,
            }
        )

    companies = sorted({k[0] for k in keys})
    years = sorted({k[1] for k in keys})
    add("companies_with_any_available_inputs", str(len(companies)), ";".join(companies))
    add("financial_years_covered", str(len(years)), ";".join(str(y) for y in years))
    add("company_year_basis_cells", str(len(keys)))
    add("result_rows_total", str(len(results)))

    for rule in RULES:
        subset = [r for r in results if r["rule_id"] == rule.rule_id]
        flags = [
            r
            for r in subset
            if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
        ]
        add(f"{rule.rule_id}_cases_evaluated_or_attempted", str(len(subset)))
        add(f"{rule.rule_id}_potential_or_detected", str(len(flags)))
        by_status = Counter(r["detection_status"] for r in subset)
        for st, n in sorted(by_status.items()):
            add(f"{rule.rule_id}_status", str(n), st)

    flagged = [
        r
        for r in results
        if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
    ]
    add("flagged_total", str(len(flagged)))
    add("exclusions_missing_required", str(len(exclusions)))
    excl_reasons = Counter(r["exclusion_reason"] for r in exclusions)
    for reason, n in excl_reasons.most_common(20):
        add("exclusion_reason", str(n), reason)

    # Evidence completeness
    ev = Counter(r["evidence_completeness"] for r in results)
    for k, n in sorted(ev.items()):
        add("evidence_completeness", str(n), k)

    # Provenance completeness among flagged
    missing_pages = sum(1 for r in flagged if not r.get("source_pdf_page_references"))
    add("flagged_missing_page_refs", str(missing_pages))
    add(
        "phase7_independence_note",
        "independent",
        "Phase 7 peer scores not merged into Phase 8 detections",
    )
    return rows
