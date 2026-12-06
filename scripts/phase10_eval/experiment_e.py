"""Experiment E — reproducibility and source integrity."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from cross_statement.engine import run_detection
from peer_anomaly.detect import run_peer_detection
from peer_anomaly.statistics import (
    IQR_MULTIPLIER,
    MODIFIED_Z_THRESHOLD,
    Z_SCORE_THRESHOLD,
)
from phase10_eval.common import anomaly_set, env_info, file_sha256, finding_key_p7, finding_key_p8, read_csv


SOURCE_FILES = [
    "data/processed/phase6/financial_observations.csv",
    "data/processed/phase6/financial_ratios.csv",
    "data/processed/phase6/temporal_metrics.csv",
    "data/processed/phase7/peer_anomaly_results.csv",
    "data/processed/phase8/cross_statement_results.csv",
    "data/processed/phase9/unified_findings.csv",
    "data/processed/phase9/explanations.csv",
]


def run_experiment_e(root: Path) -> dict[str, Any]:
    integrity: list[dict[str, str]] = []
    repro: list[dict[str, str]] = []
    env = env_info()

    # Hash sources before evaluation mutations (phase10 writes only under phase10/)
    hashes_before = {}
    for rel in SOURCE_FILES:
        path = root / rel
        digest = file_sha256(path)
        hashes_before[rel] = digest
        integrity.append(
            {
                "path": rel.replace("\\", "/"),
                "sha256_before_phase10_experiments": digest,
                "bytes": str(path.stat().st_size),
                "status": "captured",
            }
        )

    ratios = read_csv(root / "data/processed/phase6/financial_ratios.csv")
    observations = read_csv(root / "data/processed/phase6/financial_observations.csv")
    temporal = read_csv(root / "data/processed/phase6/temporal_metrics.csv")
    stored_p7 = read_csv(root / "data/processed/phase7/peer_anomaly_results.csv")
    stored_p8 = read_csv(root / "data/processed/phase8/cross_statement_results.csv")
    stored_p9 = read_csv(root / "data/processed/phase9/unified_findings.csv")

    # Controlled re-run Phase 7 baseline twice
    t0 = time.perf_counter()
    run1 = run_peer_detection(
        ratios,
        observations,
        temporal,
        min_peer_group_size=4,
        z_threshold=Z_SCORE_THRESHOLD,
        modified_z_threshold=MODIFIED_Z_THRESHOLD,
        iqr_multiplier=IQR_MULTIPLIER,
    )
    t1 = time.perf_counter()
    run2 = run_peer_detection(
        ratios,
        observations,
        temporal,
        min_peer_group_size=4,
        z_threshold=Z_SCORE_THRESHOLD,
        modified_z_threshold=MODIFIED_Z_THRESHOLD,
        iqr_multiplier=IQR_MULTIPLIER,
    )
    t2 = time.perf_counter()

    set1 = anomaly_set(run1["results"], phase="p7")
    set2 = anomaly_set(run2["results"], phase="p7")
    stored_set = anomaly_set(stored_p7, phase="p7")

    # Compare key fields stability (IDs may include sequence — compare finding keys)
    keys1 = [finding_key_p7(r) + "|" + r.get("is_anomaly", "") for r in run1["results"]]
    keys2 = [finding_key_p7(r) + "|" + r.get("is_anomaly", "") for r in run2["results"]]

    repro.append(
        {
            "check_id": "phase7_double_run_flag_set_identical",
            "result": "pass" if set1 == set2 else "fail",
            "detail": f"flags={len(set1)}; runtime_s_run1={t1-t0:.3f}; run2={t2-t1:.3f}",
            **env,
        }
    )
    repro.append(
        {
            "check_id": "phase7_double_run_row_keys_identical",
            "result": "pass" if keys1 == keys2 else "fail",
            "detail": f"rows={len(keys1)}",
            **env,
        }
    )
    repro.append(
        {
            "check_id": "phase7_rerun_matches_stored_flag_keys",
            "result": "pass" if set1 == stored_set else "fail",
            "detail": (
                f"rerun={len(set1)}; stored={len(stored_set)}; "
                f"inter={len(set1 & stored_set)}; "
                f"only_rerun={len(set1-stored_set)}; only_stored={len(stored_set-set1)}"
            ),
            **env,
        }
    )

    # Phase 8 double run
    t3 = time.perf_counter()
    p8_1 = run_detection(observations)
    t4 = time.perf_counter()
    p8_2 = run_detection(observations)
    t5 = time.perf_counter()
    s8_1 = anomaly_set(p8_1["results"], phase="p8")
    s8_2 = anomaly_set(p8_2["results"], phase="p8")
    s8_stored = anomaly_set(stored_p8, phase="p8")
    repro.append(
        {
            "check_id": "phase8_double_run_flag_set_identical",
            "result": "pass" if s8_1 == s8_2 else "fail",
            "detail": f"flags={len(s8_1)}; runtime_s={t4-t3:.3f}/{t5-t4:.3f}",
            **env,
        }
    )
    repro.append(
        {
            "check_id": "phase8_rerun_matches_stored_flag_keys",
            "result": "pass" if s8_1 == s8_stored else "fail",
            "detail": (
                f"rerun={len(s8_1)}; stored={len(s8_stored)}; inter={len(s8_1 & s8_stored)}"
            ),
            **env,
        }
    )

    # Phase 9 ID stability from stored artifacts (re-run full P9 is heavier; verify schema + IDs present)
    p9_ids = [r["explanation_id"] for r in stored_p9]
    repro.append(
        {
            "check_id": "phase9_explanation_ids_unique",
            "result": "pass" if len(p9_ids) == len(set(p9_ids)) else "fail",
            "detail": f"n={len(p9_ids)}",
            **env,
        }
    )
    repro.append(
        {
            "check_id": "phase9_source_finding_ids_present",
            "result": "pass" if all(r.get("source_finding_id") for r in stored_p9) else "fail",
            "detail": f"n={len(stored_p9)}",
            **env,
        }
    )

    # Config values recorded
    repro.append(
        {
            "check_id": "recorded_primary_config",
            "result": "pass",
            "detail": (
                f"min_peer=4;z={Z_SCORE_THRESHOLD};mz={MODIFIED_Z_THRESHOLD};"
                f"iqr={IQR_MULTIPLIER}; no RNG seed required"
            ),
            **env,
        }
    )

    # Commands documentation
    repro.append(
        {
            "check_id": "execution_commands",
            "result": "pass",
            "detail": (
                "python scripts/run_phase10_evaluation.py "
                "(internally re-invokes peer_anomaly.detect.run_peer_detection and "
                "cross_statement.engine.run_detection twice each; does not rewrite phase7/8/9)"
            ),
            **env,
        }
    )

    # Hash after experiments
    for rel in SOURCE_FILES:
        path = root / rel
        digest = file_sha256(path)
        changed = digest != hashes_before[rel]
        integrity.append(
            {
                "path": rel.replace("\\", "/"),
                "sha256_after_phase10_experiments": digest,
                "bytes": str(path.stat().st_size),
                "status": "CHANGED" if changed else "unchanged",
                "matches_before": "no" if changed else "yes",
            }
        )

    # Compact integrity summary rows for source_integrity_results.csv
    summary_integrity = []
    for rel in SOURCE_FILES:
        before = hashes_before[rel]
        after = file_sha256(root / rel)
        summary_integrity.append(
            {
                "path": rel.replace("\\", "/"),
                "sha256": after,
                "unchanged_during_phase10": "yes" if before == after else "no",
                "bytes": str((root / rel).stat().st_size),
            }
        )

    return {
        "reproducibility_results": repro,
        "source_integrity_results": summary_integrity,
        "integrity_detail": integrity,
    }
