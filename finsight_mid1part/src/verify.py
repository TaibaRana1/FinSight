"""Verification engine: deterministic rules first. Verdict + evidence ID per claim,
then a Claim Support Rate and a rule-based report-level verdict.

Claim Support Rate (label this clearly — not a scientifically validated "trust score"):
  Supported / all claims checked × 100
  Contradicted and Unverifiable claims stay visible in the counts; they are not hidden.

Report-level verdict (Python rules only — the LLM never decides this):
  Verified | Verified with warnings | Not reliable | Insufficient evidence
"""
from __future__ import annotations
from .schema import Claim, Result, Verification
from .store import EvidenceStore
from .extract import extract_claims
from . import temporal

REL_TOL = 0.005    # 0.5% numeric tolerance (or the rounding implied by the digits shown)

# Metrics FinSight recalculates in Python (check 4: calculation consistency).
COMPUTED_METRICS = {
    "RevenueGrowth", "GrossMargin", "NetMargin", "DebtToEquity", "CurrentRatio",
}


def verify_claim(claim: Claim, store: EvidenceStore, entity: str) -> Result:
    def res(verdict, expected=None, ev=None, flag=False, issues=None):
        return Result(claim=claim, verdict=verdict, expected=expected, evidence_id=ev,
                      temporal_flag=flag, issues=issues or [])

    entity = claim.entity or entity

    if not claim.metric:
        return res("Unverifiable", issues=["EVIDENCE: metric not recognised"])
    if not claim.period:
        return res("Unverifiable", issues=["TEMPORAL: no reporting period stated"])

    fact = store.get(entity, claim.metric, claim.period)
    if fact is None:
        alt = temporal.find_period_mismatch(claim, store, entity)
        if alt:
            # Advisor rule: do not call the number false if only the period is wrong —
            # flag temporal mismatch and leave the annual/period claim Unverifiable
            # unless correct-period evidence exists (it doesn't here).
            return res(
                "Unverifiable",
                alt.value,
                alt.id,
                True,
                [f"TEMPORAL: no {claim.period} evidence; value matches {alt.period} ({alt.id})"],
            )
        return res("Unverifiable", issues=[f"EVIDENCE: no evidence for {claim.metric} in {claim.period}"])

    issues, flag = [], False

    # Check 5: unit consistency (after normalisation into canonical units).
    if claim.unit and fact.unit and claim.unit != fact.unit:
        return res(
            "Unverifiable",
            fact.value,
            fact.id,
            False,
            [f"UNIT: claim unit {claim.unit} incompatible with evidence unit {fact.unit} ({fact.id})"],
        )

    tol = max(claim.tol_abs, REL_TOL * abs(fact.value))
    if abs(claim.value - fact.value) <= tol:
        verdict = "Supported"
    else:
        verdict = "Contradicted"
        alt = temporal.find_period_mismatch(claim, store, entity)
        if alt:
            flag = True
            issues.append(
                f"TEMPORAL: value matches {alt.period} ({alt.id}), but report states {claim.period}"
            )
        if claim.metric in COMPUTED_METRICS:
            issues.append(
                f"CALCULATION: {claim.metric} from Python formulas is {fact.value:,.4g} "
                f"{fact.unit}; report says {claim.value:,.4g}"
            )
        else:
            issues.append(
                f"NUMERICAL: report says {claim.value:,.2f}, evidence says {fact.value:,.2f} ({fact.id})"
            )

    cp = temporal.check_citation_period(claim, store)
    if cp:
        flag = True
        issues.append(cp)
    if not claim.cited_ids:
        issues.append("EVIDENCE: no evidence ID cited")
    elif not set(claim.cited_ids).intersection({fact.id, *fact.inputs}):
        issues.append(f"EVIDENCE: citations do not link to this claim's evidence ({fact.id})")
    for cid in claim.cited_ids:
        if store.by_id(cid) is None:
            issues.append(f"EVIDENCE: cited evidence ID not found: {cid}")
    return res(verdict, fact.value, fact.id, flag, issues)


def verify_report(text: str, store: EvidenceStore, entity: str, use_llm: bool = False) -> Verification:
    results = [verify_claim(c, store, entity) for c in extract_claims(text, use_llm, entity=entity)]
    counts = {v: sum(r.verdict == v for r in results) for v in ("Supported", "Contradicted", "Unverifiable")}
    counts["TemporalFlags"] = sum(r.temporal_flag for r in results)
    counts["EvidenceFlags"] = sum(
        any(issue.startswith("EVIDENCE:") for issue in r.issues) for r in results
    )
    counts["UnitFlags"] = sum(
        any(issue.startswith("UNIT:") for issue in r.issues) for r in results
    )
    counts["CalculationFlags"] = sum(
        any(issue.startswith("CALCULATION:") for issue in r.issues) for r in results
    )
    total = len(results)
    verifiable = counts["Supported"] + counts["Contradicted"]
    clean = sum(
        r.verdict == "Supported"
        and not r.temporal_flag
        and not any(issue.startswith("EVIDENCE:") for issue in r.issues)
        for r in results
    )
    counts["TrustworthySupported"] = clean
    # Claim Support Rate = Supported / all claims checked (advisor Mid-Eval formula).
    support_rate = round(counts["Supported"] / total * 100, 1) if total else None
    return Verification(
        results=results,
        trust_score=support_rate,
        coverage=round(verifiable / total, 3) if total else 0.0,
        counts=counts,
    )


def decision_verdict(verification: Verification, company: str = "") -> dict:
    """Rule-based report-level verdict (LLM never decides this).

    Verified | Verified with warnings | Not reliable | Insufficient evidence
    """
    name = company or "this company"
    supported = verification.counts.get("Supported", 0)
    contradicted = verification.counts.get("Contradicted", 0)
    unverifiable = verification.counts.get("Unverifiable", 0)
    temporal = verification.counts.get("TemporalFlags", 0)
    total = len(verification.results)
    rate = verification.trust_score

    if total == 0 or (supported + contradicted) == 0:
        return {
            "action": "INSUFFICIENT EVIDENCE",
            "level": "warn",
            "headline": f"Insufficient evidence to verify the report on {name}",
            "detail": (
                "Too few claims could be checked against financial evidence. "
                "FinSight will not give a reassuring overall verdict."
            ),
            "claim_support_rate": rate,
        }

    material_fail = contradicted >= 1 or temporal >= 1
    if material_fail:
        return {
            "action": "NOT RELIABLE",
            "level": "bad",
            "headline": f"Not reliable — material claim errors on {name}",
            "detail": (
                f"Claim support rate {rate}%. "
                f"{contradicted} contradicted, {temporal} temporal flag(s), "
                f"{unverifiable} unverifiable. "
                "At least one material number or period error remains unresolved."
            ),
            "claim_support_rate": rate,
        }

    if unverifiable >= 1 or verification.counts.get("EvidenceFlags", 0) >= 1:
        return {
            "action": "VERIFIED WITH WARNINGS",
            "level": "warn",
            "headline": f"Verified with warnings for {name}",
            "detail": (
                f"Claim support rate {rate}%. No unresolved material contradiction, "
                f"but {unverifiable} unverifiable claim(s) or citation issues remain."
            ),
            "claim_support_rate": rate,
        }

    return {
        "action": "VERIFIED",
        "level": "good",
        "headline": f"Verified — material claims check out for {name}",
        "detail": (
            f"Claim support rate {rate}%. All checked claims are Supported with no "
            "temporal mismatches. This rates report verification quality, not investment merit."
        ),
        "claim_support_rate": rate,
    }
