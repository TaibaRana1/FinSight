"""
Trustworthiness Score.

A single 0-100 reliability score for the generated report, plus a
breakdown of what drove it. Weights are an explicit, documented policy
decision (not learned) — appropriate for a POC where the goal is to
show the scoring logic is auditable, not to claim a validated weighting.

Policy:
  - Each MISMATCH on a numeric claim costs more than an UNVERIFIABLE one,
    because a confidently wrong number is more dangerous than an
    unsupported one.
  - Each high-severity temporal flag costs more than a medium one.
  - Evaluative (ungrounded) claims cost a small, fixed amount each —
    they are a real trust concern but not a numeric error.
  - Score never goes below 0 or above 100.
"""

WEIGHTS = {
    "mismatch": 12,
    "unverifiable_numeric": 4,
    "evaluative_unverifiable": 3,
    "temporal_high": 10,
    "temporal_medium": 5,
}


def compute_trust_score(numeric_results, evaluative_results, temporal_flags):
    score = 100.0
    breakdown = []

    n_mismatch = sum(1 for r in numeric_results if r["status"] == "MISMATCH")
    n_unverifiable = sum(1 for r in numeric_results if r["status"] == "UNVERIFIABLE")
    n_evaluative = len(evaluative_results)
    n_temporal_high = sum(1 for f in temporal_flags["claim_flags"] + temporal_flags["news_flags"]
                           if f["severity"] == "high")
    n_temporal_medium = sum(1 for f in temporal_flags["claim_flags"] + temporal_flags["news_flags"]
                             if f["severity"] == "medium")

    def deduct(count, weight, label):
        nonlocal score
        if count:
            pts = count * weight
            score -= pts
            breakdown.append({"label": label, "count": count, "points_deducted": pts})

    deduct(n_mismatch, WEIGHTS["mismatch"], "Numeric claims contradicted by source data")
    deduct(n_unverifiable, WEIGHTS["unverifiable_numeric"], "Numeric claims with no traceable evidence")
    deduct(n_evaluative, WEIGHTS["evaluative_unverifiable"], "Evaluative claims with no supporting dataset")
    deduct(n_temporal_high, WEIGHTS["temporal_high"], "High-severity temporal inconsistencies")
    deduct(n_temporal_medium, WEIGHTS["temporal_medium"], "Medium-severity temporal inconsistencies")

    score = max(0.0, min(100.0, score))

    total_numeric = len(numeric_results)
    verified = sum(1 for r in numeric_results if r["status"] == "VERIFIED")

    return {
        "score": round(score, 1),
        "verified_count": verified,
        "total_numeric_claims": total_numeric,
        "mismatch_count": n_mismatch,
        "unverifiable_count": n_unverifiable,
        "evaluative_count": n_evaluative,
        "temporal_high_count": n_temporal_high,
        "temporal_medium_count": n_temporal_medium,
        "breakdown": breakdown,
    }
