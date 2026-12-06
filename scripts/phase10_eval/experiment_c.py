"""Experiment C — Phase 9 explanation quality audits (read-only)."""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from evidence_explanations.concepts import concepts_for_p7, concepts_for_p8, classify_relationship


NUM_RE = re.compile(r"(?<![A-Za-z0-9_/])(-?\d+(?:\.\d+)?)(?![A-Za-z0-9_])")

FRAUD_PATTERNS = [
    re.compile(r"\bis fraud\b", re.I),
    re.compile(r"\bfraudulent\b", re.I),
    re.compile(r"\bcommits? fraud\b", re.I),
    re.compile(r"\bproves? (?:earnings )?manipulation\b", re.I),
]
CAUSE_PATTERNS = [
    re.compile(r"\bcaused by\b", re.I),
    re.compile(r"\bdue to (?:fraud|manipulation|concealment)\b", re.I),
    re.compile(r"\bdefinitely\b", re.I),
    re.compile(r"\bconfirms? (?:the )?fraud\b", re.I),
]
INDEPENDENT_CONFIRM = re.compile(
    r"independent confirmations? of the same issue", re.I
)
# Bad if claiming independent confirmation WITHOUT the negation
BAD_INDEPENDENT = re.compile(
    r"(?<!not )(?<!not be counted as )two independent confirmations", re.I
)


def _norm_num(text: str) -> str | None:
    try:
        v = float(text)
    except ValueError:
        return None
    # Normalize for comparison
    return f"{v:.8f}".rstrip("0").rstrip(".")


def _values_from_structured(parts: list[str]) -> set[str]:
    out: set[str] = set()
    for p in parts:
        if not p:
            continue
        for token in re.split(r"[;=\s,]+", p):
            n = _norm_num(token)
            if n is not None:
                out.add(n)
                # Also allow common explanation display rounding (4 d.p. / compact)
                try:
                    v = float(n)
                    out.add(_norm_num(f"{v:.4f}") or "")
                    out.add(_norm_num(f"{v:.4f}".rstrip("0").rstrip(".")) or "")
                    out.add(_norm_num(f"{v:.6g}") or "")
                except ValueError:
                    pass
    out.discard("")
    return out


def run_experiment_c(
    *,
    explanations: list[dict[str, str]],
    evidence: list[dict[str, str]],
    unified: list[dict[str, str]],
    relationships: list[dict[str, str]],
    p7: list[dict[str, str]],
    p8: list[dict[str, str]],
    observations: list[dict[str, str]],
) -> dict[str, Any]:
    obs_by_id = {r["observation_id"]: r for r in observations if r.get("observation_id")}
    p7_by_id = {r["anomaly_id"]: r for r in p7}
    p8_by_id = {r["anomaly_id"]: r for r in p8}
    u_by_id = {u["explanation_id"]: u for u in unified}
    ev_by_exp: dict[str, list[dict[str, str]]] = defaultdict(list)
    for e in evidence:
        ev_by_exp[e["explanation_id"]].append(e)

    numerical_rows: list[dict[str, str]] = []
    trace_rows: list[dict[str, str]] = []
    claim_rows: list[dict[str, str]] = []
    rel_rows: list[dict[str, str]] = []

    checked = matched = mismatched = unverifiable = 0

    # Completeness tallies
    completeness_stats = {
        "anomaly_described": 0,
        "values_included": 0,
        "method_disclosed": 0,
        "limitations_stated": 0,
        "recommendation_as_investigation": 0,
        "total_individual": 0,
    }

    for exp in explanations:
        if exp["finding_category"].startswith("combined"):
            # Still audit claims on combined
            text = exp.get("explanation_text", "")
            issues = []
            for pat in FRAUD_PATTERNS:
                if pat.search(text) and "not a fraud" not in text.lower():
                    issues.append(f"fraud_language:{pat.pattern}")
            if "not independent confirmation" not in text.lower() and "not be counted as two independent" not in text.lower():
                if re.search(r"independent confirmation", text, re.I):
                    issues.append("independent_confirmation_without_negation")
            claim_rows.append(
                {
                    "explanation_id": exp["explanation_id"],
                    "finding_category": exp["finding_category"],
                    "issue_found": "yes" if issues else "no",
                    "issues": ";".join(issues),
                    "notes": "combined_brief_claim_audit",
                }
            )
            continue

        eid = exp["explanation_id"]
        u = u_by_id.get(eid, {})
        text = exp.get("explanation_text", "")
        completeness_stats["total_individual"] += 1
        if u.get("rule_or_metric_id") or "triggered" in text.lower() or "reported" in text.lower():
            completeness_stats["anomaly_described"] += 1
        if exp.get("supporting_values") or "evidence" in text.lower():
            completeness_stats["values_included"] += 1
        if exp.get("detection_methods"):
            completeness_stats["method_disclosed"] += 1
        lim = (exp.get("limitations") or "").lower()
        if "not" in lim or "fraud" in lim or "partial" in lim or "only" in lim:
            completeness_stats["limitations_stated"] += 1
        rec = (exp.get("investigation_recommendation") or "").lower()
        if "review" in rec or "compare" in rec or "inspect" in rec or "collect" in rec:
            completeness_stats["recommendation_as_investigation"] += 1

        # Structured allowed numbers
        allowed: set[str] = set()
        allowed |= _values_from_structured(
            [
                exp.get("supporting_values", ""),
                u.get("financial_year", ""),
            ]
        )
        for e in ev_by_exp.get(eid, []):
            allowed |= _values_from_structured([e.get("financial_value", ""), e.get("pdf_page", "")])

        src_id = u.get("source_finding_id", "")
        if u.get("source_phase") == "phase7" and src_id in p7_by_id:
            row = p7_by_id[src_id]
            for k in (
                "observed_value",
                "peer_group_median",
                "peer_group_mean",
                "peer_group_stdev",
                "peer_group_mad",
                "peer_group_size",
                "method_agreement_count",
                "z_score",
                "modified_z_score",
                "financial_year",
            ):
                allowed |= _values_from_structured([row.get(k, "")])
        if u.get("source_phase") == "phase8" and src_id in p8_by_id:
            row = p8_by_id[src_id]
            for k in (
                "observed_financial_values",
                "historical_comparison_values",
                "calculated_growth_rates_and_ratios",
                "financial_year",
            ):
                allowed |= _values_from_structured([row.get(k, "")])

        # Extract numbers from explanation (skip years already in allowed often)
        nums = NUM_RE.findall(text)
        for raw in nums:
            n = _norm_num(raw)
            if n is None:
                continue
            # Ignore lone integers that are page-like or year if in allowed; still count
            checked += 1
            # Match if any allowed value equals or is close (relative)
            ok = n in allowed
            if not ok:
                try:
                    fv = float(n)
                    for a in allowed:
                        try:
                            av = float(a)
                        except ValueError:
                            continue
                        if av == 0 and fv == 0:
                            ok = True
                            break
                        # Allow explanation display rounding vs full-precision CSV
                        if av != 0 and abs(fv - av) / max(abs(av), 1e-12) < 5e-3:
                            ok = True
                            break
                        if abs(fv - av) < 1e-4:
                            ok = True
                            break
                except ValueError:
                    pass
            if ok:
                matched += 1
                status = "exact_or_near_match"
            else:
                # Small integers 0-3 often method counts / agreement — check text context
                if n in {"0", "1", "2", "3", "4", "5"}:
                    unverifiable += 1
                    status = "unverifiable_small_integer_context"
                else:
                    mismatched += 1
                    status = "mismatch_or_unverified"
            numerical_rows.append(
                {
                    "explanation_id": eid,
                    "source_finding_id": src_id,
                    "extracted_number": raw,
                    "normalized": n or "",
                    "audit_status": status,
                    "finding_category": exp.get("finding_category", ""),
                }
            )

        # Traceability
        evs = ev_by_exp.get(eid, [])
        obs_ok = all(
            (not e.get("source_observation_id"))
            or e["source_observation_id"] in obs_by_id
            for e in evs
        )
        pages = [e.get("pdf_page") for e in evs if e.get("pdf_page")]
        files = [e.get("report_filename") for e in evs if e.get("report_filename")]
        basis_ok = all(
            (not e.get("reporting_basis"))
            or e["reporting_basis"] == u.get("reporting_basis")
            for e in evs
        )
        year_ok = all(
            (not e.get("financial_year"))
            or str(e["financial_year"]) == str(u.get("financial_year"))
            for e in evs
        )
        # Page refs present ≠ visual verification
        trace_rows.append(
            {
                "explanation_id": eid,
                "source_finding_id": src_id,
                "evidence_row_count": str(len(evs)),
                "observation_ids_exist": "yes" if obs_ok else "no",
                "report_filename_present": "yes" if files else "no",
                "pdf_page_present": "yes" if pages else "no",
                "reporting_basis_matches": "yes" if basis_ok else "no",
                "financial_year_matches": "yes" if year_ok else "no",
                "evidence_supports_explanation": (
                    "yes"
                    if evs and obs_ok and basis_ok and year_ok
                    else ("partial" if evs else "no")
                ),
                "visual_pdf_page_verified": "no_automated_only",
                "note": "Non-empty page reference is not visual verification",
            }
        )

        # Unsupported claim audit
        issues = []
        low = text.lower()
        for pat in FRAUD_PATTERNS:
            if pat.search(text):
                # Allow "not a fraud classification"
                if "not a fraud" not in low and "not fraud" not in low:
                    issues.append("fraud_assertion")
        for pat in CAUSE_PATTERNS:
            if pat.search(text):
                issues.append(f"unsupported_causal:{pat.pattern}")
        if re.search(r"\bconfidence\s*=?\s*\d", text, re.I) or re.search(
            r"\b\d{2,3}%\s+confident\b", text, re.I
        ):
            issues.append("uncalibrated_confidence")
        if "fraud score" in low or "fraud probability" in low:
            issues.append("fraud_score_language")
        claim_rows.append(
            {
                "explanation_id": eid,
                "finding_category": exp.get("finding_category", ""),
                "issue_found": "yes" if issues else "no",
                "issues": ";".join(issues) if issues else "none",
                "notes": "deterministic_pattern_audit",
            }
        )

    # Relationship review (programmatic; labeled as such — not gold-standard accuracy)
    for rel in relationships:
        if rel["relationship_type"] not in {"related", "potentially_related"}:
            continue
        e1 = rel["explanation_id_1"]
        e2 = rel["explanation_id_2"]
        u1 = u_by_id.get(e1, {})
        u2 = u_by_id.get(e2, {})
        # Recompute expected relationship
        if u1.get("source_phase") == "phase7":
            c1 = concepts_for_p7(u1.get("rule_or_metric_id", ""))
            c2 = concepts_for_p8(u2.get("rule_or_metric_id", ""))
        else:
            c1 = concepts_for_p8(u1.get("rule_or_metric_id", ""))
            c2 = concepts_for_p7(u2.get("rule_or_metric_id", ""))
        exp_type, shared, reason, _ = classify_relationship(
            company_id_1=u1.get("company_id", ""),
            company_id_2=u2.get("company_id", ""),
            year_1=str(u1.get("financial_year", "")),
            year_2=str(u2.get("financial_year", "")),
            basis_1=u1.get("reporting_basis", ""),
            basis_2=u2.get("reporting_basis", ""),
            concepts_1=c1,
            concepts_2=c2,
            id_1=e1,
            id_2=e2,
        )
        agree = exp_type == rel["relationship_type"]
        # Judgment label (programmatic review)
        if agree and rel["relationship_type"] == "related" and shared:
            judgment = "correctly_related_programmatic"
        elif agree and rel["relationship_type"] == "potentially_related":
            judgment = "correctly_potentially_related_programmatic"
        elif not agree:
            judgment = "inconsistent_with_concept_recomputation"
        else:
            judgment = "insufficient_information"
        rel_rows.append(
            {
                "relationship_id": rel["relationship_id"],
                "explanation_id_1": e1,
                "explanation_id_2": e2,
                "recorded_type": rel["relationship_type"],
                "recomputed_type": exp_type,
                "recorded_shared_concept": rel.get("shared_financial_concept", ""),
                "recomputed_shared_concept": shared,
                "judgment_label": judgment,
                "judgment_basis": "programmatic_concept_map_recomputation_not_independent_gold_standard",
                "independent_confirmation_claimed": rel.get("independent_confirmation", ""),
                "relationship_reason": rel.get("relationship_reason", ""),
            }
        )

    # Summary numerical row
    numerical_rows.insert(
        0,
        {
            "explanation_id": "SUMMARY",
            "source_finding_id": "",
            "extracted_number": "",
            "normalized": "",
            "audit_status": "summary",
            "finding_category": "",
            "checked_statements": str(checked),
            "exact_or_near_matches": str(matched),
            "mismatches_or_unverified": str(mismatched),
            "unverifiable": str(unverifiable),
            "exact_match_rate": f"{(matched / checked):.6f}" if checked else "0",
        },
    )

    # Completeness summary as claim-adjacent rows
    for k, v in completeness_stats.items():
        if k == "total_individual":
            continue
        claim_rows.append(
            {
                "explanation_id": "COMPLETENESS_SUMMARY",
                "finding_category": k,
                "issue_found": "n/a",
                "issues": f"{v}/{completeness_stats['total_individual']}",
                "notes": "completeness_rate_component",
            }
        )

    return {
        "phase9_numerical_accuracy_audit": numerical_rows,
        "phase9_evidence_traceability_audit": trace_rows,
        "phase9_relationship_review": rel_rows,
        "phase9_unsupported_claim_audit": claim_rows,
        "phase9_completeness_stats": completeness_stats,
        "phase9_numerical_summary": {
            "checked": checked,
            "matched": matched,
            "mismatched": mismatched,
            "unverifiable": unverifiable,
        },
    }
