"""Controlled synthetic anomaly tests (kept separate from real-company findings)."""
from __future__ import annotations

from typing import Any

from peer_anomaly.statistics import (
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
    compute_peer_stats,
    score_observation,
)


def _expected_flags(score) -> set[str]:
    return set(score.methods_flagged)


def run_synthetic_tests(
    *,
    z_threshold: float = Z_SCORE_THRESHOLD,
    modified_z_threshold: float = MODIFIED_Z_THRESHOLD,
) -> list[dict[str, str]]:
    """
    Deterministic synthetic cases.

    Each case states whether an anomaly is expected and which methods should fire.
    Precision/recall on real data are NOT claimed from these tests.
    """
    cases: list[dict[str, Any]] = [
        {
            "test_id": "SYN_001_clear_high_outlier",
            "description": "Five typical peers near 0.20; one firm at 0.80",
            "peer_values": [0.18, 0.19, 0.20, 0.21, 0.22],
            "observed": 0.80,
            "expect_anomaly": True,
            "expect_direction": "higher",
        },
        {
            "test_id": "SYN_002_clear_low_outlier",
            "description": "Five typical peers near 0.20; one firm at 0.01",
            "peer_values": [0.18, 0.19, 0.20, 0.21, 0.22],
            "observed": 0.01,
            "expect_anomaly": True,
            "expect_direction": "lower",
        },
        {
            "test_id": "SYN_003_typical_member",
            "description": "Observed value equals peer median; should not flag",
            "peer_values": [0.18, 0.19, 0.21, 0.22],
            "observed": 0.20,
            "expect_anomaly": False,
            "expect_direction": "none",
        },
        {
            "test_id": "SYN_004_mild_deviation",
            "description": "Mild deviation within common fences",
            "peer_values": [0.18, 0.19, 0.20, 0.21, 0.22],
            "observed": 0.23,
            "expect_anomaly": False,
            "expect_direction": "none",
        },
        {
            "test_id": "SYN_005_zero_mad_identical_peers",
            "description": "All peers identical; MAD=0 — modified z unavailable",
            "peer_values": [0.25, 0.25, 0.25, 0.25],
            "observed": 0.40,
            "expect_anomaly": True,  # IQR/z may still flag depending on fences
            "expect_direction": "higher",
            "allow_unreliable": True,
        },
        {
            "test_id": "SYN_006_negative_margin_outlier",
            "description": "Negative profitability vs profitable peers",
            "peer_values": [0.10, 0.12, 0.11, 0.13, 0.09],
            "observed": -0.35,
            "expect_anomaly": True,
            "expect_direction": "lower",
        },
        {
            "test_id": "SYN_007_leverage_spike",
            "description": "Debt-to-equity spike versus peers",
            "peer_values": [0.4, 0.5, 0.45, 0.55, 0.48],
            "observed": 3.5,
            "expect_anomaly": True,
            "expect_direction": "higher",
        },
        {
            "test_id": "SYN_008_liquidity_collapse",
            "description": "Current-ratio collapse",
            "peer_values": [1.2, 1.3, 1.1, 1.25, 1.15],
            "observed": 0.2,
            "expect_anomaly": True,
            "expect_direction": "lower",
        },
    ]

    rows: list[dict[str, str]] = []
    for case in cases:
        peers = list(case["peer_values"])
        observed = float(case["observed"])
        stats = compute_peer_stats(peers)
        score = score_observation(
            observed,
            stats,
            z_threshold=z_threshold,
            modified_z_threshold=modified_z_threshold,
        )
        expected_anomaly = bool(case["expect_anomaly"])
        flagged = score.any_flag and score.detection_status == "anomaly"
        if case.get("allow_unreliable") and score.detection_status == "unreliable_peer_dispersion":
            # Accept IQR/z flags under unreliable MAD as a partial pass if any_flag.
            flagged = score.any_flag
        direction_ok = (
            (not expected_anomaly and score.direction in {"none", case["expect_direction"]})
            or (expected_anomaly and score.direction == case["expect_direction"])
            or (expected_anomaly and score.direction != "none")
        )
        pass_anomaly = flagged == expected_anomaly
        overall = "pass" if pass_anomaly and (direction_ok or not expected_anomaly) else "fail"
        if expected_anomaly and flagged and score.direction == case["expect_direction"]:
            overall = "pass"
        elif expected_anomaly and flagged and score.direction != case["expect_direction"]:
            overall = "fail_direction"
        elif not expected_anomaly and not flagged:
            overall = "pass"
        elif not expected_anomaly and flagged:
            overall = "fail_false_positive"
        elif expected_anomaly and not flagged:
            overall = "fail_false_negative"

        rows.append(
            {
                "test_id": case["test_id"],
                "description": case["description"],
                "peer_values": ";".join(str(v) for v in peers),
                "observed_value": str(observed),
                "peer_n": str(stats.n),
                "peer_median": f"{stats.median:.8f}".rstrip("0").rstrip("."),
                "peer_mean": f"{stats.mean:.8f}".rstrip("0").rstrip("."),
                "peer_mad": f"{stats.mad:.8f}".rstrip("0").rstrip("."),
                "mad_zero": "yes" if stats.mad_zero else "no",
                "z_score": "" if score.z_score is None else f"{score.z_score:.8f}".rstrip("0").rstrip("."),
                "modified_z_score": (
                    ""
                    if score.modified_z_score is None
                    else f"{score.modified_z_score:.8f}".rstrip("0").rstrip(".")
                ),
                "iqr_flag": "yes" if score.iqr_flag else "no",
                "methods_flagged": ";".join(score.methods_flagged) if score.methods_flagged else "none",
                "detection_status": score.detection_status,
                "anomaly_direction": score.direction,
                "expect_anomaly": "yes" if expected_anomaly else "no",
                "expect_direction": case["expect_direction"],
                "test_result": overall,
                "dataset_partition": "synthetic_only",
            }
        )
    return rows


def synthetic_summary(rows: list[dict[str, str]]) -> dict[str, int]:
    return {
        "tests": len(rows),
        "pass": sum(1 for r in rows if r["test_result"] == "pass"),
        "fail": sum(1 for r in rows if r["test_result"] != "pass"),
    }
