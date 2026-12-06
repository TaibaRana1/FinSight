"""Phase 10 evaluation figures from actual experiment outputs."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)
    return path


def generate_figures(
    *,
    robustness: list[dict[str, str]],
    method_agreement: list[dict[str, str]],
    stability: list[dict[str, str]],
    p8_sensitivity: list[dict[str, str]],
    traceability: list[dict[str, str]],
    data_quality: list[dict[str, str]],
    out_dir: Path,
) -> list[str]:
    paths: list[Path] = []

    # Peer-size sensitivity
    size_rows = [r for r in robustness if r["config_id"].startswith("peer_size_n")]
    if size_rows:
        labels = [r["config_id"].replace("peer_size_", "") for r in size_rows]
        flags = [int(r["total_flags"]) for r in size_rows]
        multi = [int(r["multi_method_flags"]) for r in size_rows]
        scored = [int(r["cells_scored"]) for r in size_rows]
        fig, ax = plt.subplots(figsize=(8, 4))
        x = range(len(labels))
        ax.bar([i - 0.2 for i in x], flags, width=0.4, label="flags", color="#4C78A8")
        ax.bar([i + 0.2 for i in x], multi, width=0.4, label="multi-method", color="#F58518")
        ax.set_xticks(list(x))
        ax.set_xticklabels(labels)
        ax.set_ylabel("count")
        ax.set_title("Phase 7 peer-size sensitivity (evaluation re-runs)")
        ax.legend()
        for i, s in enumerate(scored):
            ax.text(i, max(flags[i], multi[i]) + 1, f"scored={s}", ha="center", fontsize=7)
        paths.append(_save(fig, out_dir / "peer_size_sensitivity.png"))

    # Method agreement
    interesting = [
        r
        for r in method_agreement
        if r["metric"]
        in {
            "only_z_score",
            "only_modified_z_score",
            "only_iqr",
            "two_method_agreement",
            "three_method_agreement",
        }
    ]
    if interesting:
        fig, ax = plt.subplots(figsize=(9, 4))
        labels = [r["metric"] for r in interesting]
        vals = [int(r["count"]) for r in interesting]
        ax.bar(labels, vals, color="#54A24B")
        ax.set_title("Phase 7 baseline method agreement")
        ax.tick_params(axis="x", rotation=25)
        paths.append(_save(fig, out_dir / "method_agreement.png"))

    # Flag stability Jaccard
    if stability:
        fig, ax = plt.subplots(figsize=(9, 4))
        labels = [r["other_config"] for r in stability]
        vals = [float(r["jaccard_overall"]) for r in stability]
        ax.bar(labels, vals, color="#E45756")
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("Jaccard vs baseline n=4")
        ax.set_title("Phase 7 flag-set stability (flagged cells only)")
        ax.tick_params(axis="x", rotation=30)
        paths.append(_save(fig, out_dir / "flag_stability_jaccard.png"))

    # Cross-statement rule sensitivity (baseline flags by rule)
    base_rules = [
        r
        for r in p8_sensitivity
        if r["config_id"] == "baseline_primary" and r["rule_id"].startswith("R")
        and r.get("rule_name")
        and not str(r.get("rule_name", "")).startswith("HIST")
    ]
    # dedupe by rule_id first occurrence with flagged_total numeric
    seen = set()
    base_rules_u = []
    for r in base_rules:
        if r["rule_id"] in seen:
            continue
        if r.get("flagged_total", "").replace(".", "", 1).isdigit() or r.get("flagged_total", "").isdigit():
            seen.add(r["rule_id"])
            base_rules_u.append(r)
    if base_rules_u:
        fig, ax = plt.subplots(figsize=(8, 4))
        labels = [r["rule_id"] for r in base_rules_u]
        vals = [int(float(r["flagged_total"])) for r in base_rules_u]
        ax.bar(labels, vals, color="#72B7B2")
        ax.set_title("Phase 8 baseline flagged counts by rule")
        ax.set_ylabel("flags")
        paths.append(_save(fig, out_dir / "cross_statement_rule_flags.png"))

    # Threshold sensitivity flagged totals by config (sum over R1-R6)
    config_flag_totals = {}
    for r in p8_sensitivity:
        if r["config_id"] in {"baseline_primary", "permissive", "strict"} and r["rule_id"] in {
            "R1", "R2", "R3", "R4", "R5", "R6"
        }:
            try:
                config_flag_totals.setdefault(r["config_id"], 0)
                config_flag_totals[r["config_id"]] += int(float(r["flagged_total"]))
            except ValueError:
                pass
    # Avoid double-counting if multiple rows per rule — use max by taking unique via rebuild
    # Recompute carefully
    from collections import defaultdict

    tmp: dict[str, dict[str, int]] = defaultdict(dict)
    for r in p8_sensitivity:
        if r["config_id"] in {"baseline_primary", "permissive", "strict"} and r["rule_id"].startswith("R"):
            if str(r.get("rule_name", "")).startswith("HIST"):
                continue
            try:
                tmp[r["config_id"]][r["rule_id"]] = int(float(r["flagged_total"]))
            except ValueError:
                pass
    if tmp:
        fig, ax = plt.subplots(figsize=(7, 4))
        labels = list(tmp.keys())
        vals = [sum(tmp[c].values()) for c in labels]
        ax.bar(labels, vals, color="#B279A2")
        ax.set_title("Phase 8 total flags under threshold configs")
        paths.append(_save(fig, out_dir / "cross_statement_threshold_sensitivity.png"))

    # Evidence completeness from traceability
    if traceability:
        from collections import Counter

        c = Counter(r.get("evidence_supports_explanation") for r in traceability)
        fig, ax = plt.subplots(figsize=(6, 4))
        labels = sorted(c.keys())
        ax.bar(labels, [c[k] for k in labels], color="#FF9D98")
        ax.set_title("Phase 9 evidence support assessment")
        paths.append(_save(fig, out_dir / "explanation_evidence_completeness.png"))

    # Data coverage: available vs unit_unknown
    cov = {
        r["metric"]: r["value"]
        for r in data_quality
        if r["metric"]
        in {
            "available_absolute_pkr_current",
            "unit_unknown_current",
            "current_period_observations",
        }
    }
    if cov:
        fig, ax = plt.subplots(figsize=(7, 4))
        labels = list(cov.keys())
        vals = [int(cov[k]) for k in labels]
        ax.bar(labels, vals, color="#4C78A8")
        ax.set_title("Phase 6 current-period data coverage")
        ax.tick_params(axis="x", rotation=20)
        paths.append(_save(fig, out_dir / "data_coverage.png"))

    return [str(p) for p in paths]
