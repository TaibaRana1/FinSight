"""Phase 8 research figures (real vs synthetic labeled)."""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def plot_flags_by_rule(results: list[dict[str, str]], out_dir: Path) -> Path:
    flagged = [
        r
        for r in results
        if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
    ]
    counts = Counter(r["rule_id"] for r in flagged)
    rules = [f"R{i}" for i in range(1, 7)]
    values = [counts.get(r, 0) for r in rules]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(rules, values, color="#4C78A8")
    ax.set_title("REAL company flags by rule (potential + detected)")
    ax.set_ylabel("count")
    ax.text(0.01, 0.98, "REAL data only", transform=ax.transAxes, va="top", fontsize=8, color="dimgray")
    path = out_dir / "flags_by_rule.png"
    _save(fig, path)
    return path


def plot_status_mix(results: list[dict[str, str]], out_dir: Path) -> Path:
    counts = Counter(r["detection_status"] for r in results)
    labels = sorted(counts.keys())
    values = [counts[k] for k in labels]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(labels, values, color="#54A24B")
    ax.set_title("REAL detection status mix (all rules)")
    ax.tick_params(axis="x", rotation=30)
    ax.text(0.01, 0.98, "REAL data only", transform=ax.transAxes, va="top", fontsize=8, color="dimgray")
    path = out_dir / "status_mix.png"
    _save(fig, path)
    return path


def plot_company_flag_heatmap(results: list[dict[str, str]], out_dir: Path) -> Path:
    flagged = [
        r
        for r in results
        if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
    ]
    companies = sorted({r["company_id"] for r in results})
    rules = [f"R{i}" for i in range(1, 7)]
    grid = [[0 for _ in rules] for _ in companies]
    c_idx = {c: i for i, c in enumerate(companies)}
    r_idx = {r: i for i, r in enumerate(rules)}
    for row in flagged:
        grid[c_idx[row["company_id"]]][r_idx[row["rule_id"]]] += 1

    fig, ax = plt.subplots(figsize=(8, max(4, 0.35 * len(companies))))
    im = ax.imshow(grid, aspect="auto", cmap="YlOrRd")
    ax.set_xticks(range(len(rules)))
    ax.set_xticklabels(rules)
    ax.set_yticks(range(len(companies)))
    ax.set_yticklabels(companies, fontsize=8)
    ax.set_title("REAL flag counts by company × rule")
    fig.colorbar(im, ax=ax, fraction=0.03, label="flags")
    path = out_dir / "company_rule_heatmap.png"
    _save(fig, path)
    return path


def plot_r1_scatter(results: list[dict[str, str]], out_dir: Path) -> Path:
    rows = [r for r in results if r["rule_id"] == "R1" and r["evidence_completeness"] == "complete"]
    xs, ys, colors = [], [], []
    for r in rows:
        # parse pat_growth / ocf_growth from calculated field
        bits = dict(
            part.split("=", 1)
            for part in (r.get("calculated_growth_rates_and_ratios") or "").split(";")
            if "=" in part
        )
        try:
            x = float(bits.get("pat_growth", "nan"))
            y = float(bits.get("ocf_growth", "nan"))
        except ValueError:
            continue
        xs.append(x)
        ys.append(y)
        colors.append(
            "#E45756"
            if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
            else "#4C78A8"
        )
    fig, ax = plt.subplots(figsize=(6, 5))
    if xs:
        ax.scatter(xs, ys, c=colors, alpha=0.8)
    ax.axhline(0, color="gray", linewidth=0.8)
    ax.axvline(0, color="gray", linewidth=0.8)
    ax.set_xlabel("PAT growth")
    ax.set_ylabel("OCF growth")
    ax.set_title("REAL R1: PAT growth vs OCF growth (red=flagged)")
    path = out_dir / "r1_pat_vs_ocf_growth.png"
    _save(fig, path)
    return path


def plot_synthetic(synthetic_rows: list[dict[str, str]], out_dir: Path) -> Path:
    labels = [r["test_id"].replace("SYN_", "") for r in synthetic_rows]
    colors = ["#54A24B" if r["test_result"] == "pass" else "#E45756" for r in synthetic_rows]
    fig, ax = plt.subplots(figsize=(12, 3.5))
    ax.bar(range(len(labels)), [1] * len(labels), color=colors)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=7)
    ax.set_yticks([])
    ax.set_title("SYNTHETIC test outcomes (green=pass) — not real companies")
    path = out_dir / "synthetic_test_outcomes.png"
    _save(fig, path)
    return path


def plot_year_coverage(results: list[dict[str, str]], out_dir: Path) -> Path:
    flagged = [
        r
        for r in results
        if r["detection_status"] in {"potential_inconsistency", "detected_inconsistency"}
    ]
    by_year = Counter(r["financial_year"] for r in flagged)
    years = sorted(by_year)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(years, [by_year[y] for y in years], color="#F58518")
    ax.set_title("REAL flagged cases by financial year")
    ax.set_xlabel("FY")
    ax.set_ylabel("flags")
    path = out_dir / "flags_by_year.png"
    _save(fig, path)
    return path


def generate_all_figures(
    results: list[dict[str, str]],
    synthetic_rows: list[dict[str, str]],
    out_dir: Path,
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        plot_flags_by_rule(results, out_dir),
        plot_status_mix(results, out_dir),
        plot_company_flag_heatmap(results, out_dir),
        plot_r1_scatter(results, out_dir),
        plot_year_coverage(results, out_dir),
        plot_synthetic(synthetic_rows, out_dir),
    ]
    return [str(p) for p in paths]
