"""Shared constants for the FinSight Intelligence Kernel."""

from __future__ import annotations

# Distinct analytical concepts — never collapse into one universal risk score.
FINDING_TYPES = frozenset(
    {
        "financial_trust_summary",
        "claim_verification",
        "financial_metric",
        "temporal_consistency",
        "restatement_difference",
        # Reserved for future adapters (not emitted by Milestone 1):
        "temporal_anomaly",
        "peer_anomaly",
        "transaction_anomaly",
        "fraud_investigation_lead",
    }
)

FINDING_STATUSES = frozenset(
    {
        "informational",
        "supported",
        "contradicted",
        "unverifiable",
        "watch",
        "resolved",
        "unresolved",
    }
)

SOURCE_MODULES = frozenset(
    {
        "mid2_trust",
        "mid1_trust",
        "cause_identification",
        "ccai",
        "enterprise_fraud",
        "platform_kernel",
    }
)

MODULE_EXECUTION_STATES = frozenset(
    {
        "not_integrated",
        "integrated_not_run",
        "completed_with_findings",
        "completed_no_findings",
    }
)

# Score regimes — never interchange (see enterprise/docs/TRUST_SCORES.md).
SCORE_REGIMES = frozenset(
    {
        "claim_support_mid2_independent",
        "claim_support_mid2_generation",
        "claim_support_mid1",
        "legacy_poc_trust",
        "enterprise_fraud_risk",
        "none",
    }
)
