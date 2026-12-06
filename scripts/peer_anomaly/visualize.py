"""Research visualizations for Phase 7 (real vs synthetic clearly labeled)."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def _save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def plot_sector_year_boxplots(
    comparison_rows: list[dict[str, str]],
    out_dir: Path,
    ratio_name: str = "gross_profit_margin",
) -> Path:
    rows = [
        r
        for r in comparison_rows
        if r.get("ratio_name") == ratio_name and r.get("included_in_detection") == "yes"
    ]
    # Prefer separate basis for readability when available.
    separate = [r for r in rows if r.get("reporting_basis") == "separate"]
    use = separate if separate else rows

    by_key: dict[tuple[str, str], list[float]] = defaultdict(list)
    for r in use:
        by_key[(r["peer_sector"], r["financial_year"])].append(float(r["ratio_value"]))

    labels = []
    data = []
    for key in sorted(by_key, key=lambda k: (k[0], k[1])):
        labels.append(f"{key[0][:3]}-{key[1]}")
        data.append(by_key[key])

    fig, ax = plt.subplots(figsize=(12, 5))
    if data:
        ax.boxplot(data, tick_labels=labels, showfliers=True)
    ax.set_title(
        f"Peer distributions — {ratio_name} (real company data; basis="
        f"{'separate' if separate else 'mixed'})"
    )
    ax.set_ylabel(ratio_name)
    ax.tick_params(axis="x", rotation=45)
    ax.text(
        0.01,
        0.98,
        "REAL observations only — not synthetic",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        color="dimgray",
    )
    path = out_dir / f"boxplot_{ratio_name}.png"
    _save(fig, path)
    return path


def plot_anomaly_heatmap(results: list[dict[str, str]], out_dir: Path) -> Path:
    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    companies = sorted({r["company_id"] for r in results})
    metrics = sorted({r["financial_metric"] for r in results})
    # Count anomalies across years/bases for heatmap intensity.
    grid = np.zeros((len(companies), len(metrics)))
    c_idx = {c: i for i, c in enumerate(companies)}
    m_idx = {m: i for i, m in enumerate(metrics)}
    for r in anomalies:
        grid[c_idx[r["company_id"]], m_idx[r["financial_metric"]]] += 1

    fig, ax = plt.subplots(figsize=(11, max(4, 0.35 * len(companies))))
    im = ax.imshow(grid, aspect="auto", cmap="YlOrRd")
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels(metrics, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(companies)))
    ax.set_yticklabels(companies, fontsize=8)
    ax.set_title("Anomaly count heatmap (real companies; all years/bases)")
    fig.colorbar(im, ax=ax, fraction=0.03, label="anomaly count")
    ax.text(
        0.0,
        1.02,
        "REAL company findings — synthetic tests excluded",
        transform=ax.transAxes,
        fontsize=8,
        color="dimgray",
    )
    path = out_dir / "anomaly_heatmap.png"
    _save(fig, path)
    return path


def plot_method_agreement(results: list[dict[str, str]], out_dir: Path) -> Path:
    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    counts = {"z_score": 0, "modified_z_score": 0, "iqr": 0, "all_three": 0, "any_two": 0}
    for r in anomalies:
        methods = set((r.get("methods_flagged") or "").split(";")) - {"", "none"}
        for m in methods:
            if m in counts:
                counts[m] += 1
        if len(methods) == 3:
            counts["all_three"] += 1
        elif len(methods) == 2:
            counts["any_two"] += 1

    labels = list(counts.keys())
    values = [counts[k] for k in labels]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(labels, values, color=["#4C78A8", "#F58518", "#54A24B", "#E45756", "#B279A2"])
    ax.set_title("Detection-method agreement (real anomalies)")
    ax.set_ylabel("count")
    ax.tick_params(axis="x", rotation=30)
    ax.text(
        0.01,
        0.98,
        "REAL anomalies only",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        color="dimgray",
    )
    path = out_dir / "method_agreement.png"
    _save(fig, path)
    return path


def plot_company_vs_peers(
    results: list[dict[str, str]],
    comparison_rows: list[dict[str, str]],
    out_dir: Path,
    *,
    max_plots: int = 6,
) -> list[Path]:
    anomalies = [r for r in results if r.get("is_anomaly") == "yes"]
    # Prefer multi-method agreement examples.
    anomalies = sorted(
        anomalies,
        key=lambda r: (-int(r.get("method_agreement_count") or 0), r["company_id"]),
    )
    paths: list[Path] = []
    used = 0
    for r in anomalies:
        if used >= max_plots:
            break
        group_id = r["peer_group_id"]
        peers = [
            c
            for c in comparison_rows
            if c.get("peer_group_id") == group_id and c.get("included_in_detection") == "yes"
        ]
        if len(peers) < 3:
            continue
        labels = [c["company_id"] for c in peers]
        values = [float(c["ratio_value"]) for c in peers]
        colors = ["#E45756" if c["company_id"] == r["company_id"] else "#4C78A8" for c in peers]
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(labels, values, color=colors)
        ax.axhline(float(r["peer_group_median"]), color="black", linestyle="--", label="peer median (LOO)")
        ax.set_title(
            f"REAL: {r['company_id']} {r['financial_metric']} "
            f"FY{r['financial_year']} ({r['reporting_basis']})"
        )
        ax.set_ylabel(r["financial_metric"])
        ax.legend(fontsize=8)
        ax.tick_params(axis="x", rotation=45)
        path = out_dir / (
            f"company_vs_peers_{r['company_id']}_{r['financial_year']}_"
            f"{r['reporting_basis']}_{r['financial_metric']}.png"
        )
        _save(fig, path)
        paths.append(path)
        used += 1
    return paths


def plot_historical_trends(
    results: list[dict[str, str]],
    comparison_rows: list[dict[str, str]],
    out_dir: Path,
    *,
    ratio_name: str = "net_profit_margin",
    basis: str = "separate",
) -> Path:
    rows = [
        r
        for r in comparison_rows
        if r.get("ratio_name") == ratio_name
        and r.get("reporting_basis") == basis
        and r.get("included_in_detection") == "yes"
    ]
    by_company: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for r in rows:
        by_company[r["company_id"]].append((int(r["financial_year"]), float(r["ratio_value"])))

    anomaly_keys = {
        (r["company_id"], r["financial_year"], r["reporting_basis"], r["financial_metric"])
        for r in results
        if r.get("is_anomaly") == "yes" and r["financial_metric"] == ratio_name
    }

    fig, ax = plt.subplots(figsize=(10, 5))
    for company, series in sorted(by_company.items()):
        series = sorted(series)
        xs = [y for y, _ in series]
        ys = [v for _, v in series]
        ax.plot(xs, ys, marker="o", linewidth=1, label=company)
        for y, v in series:
            if (company, str(y), basis, ratio_name) in anomaly_keys:
                ax.scatter([y], [v], s=80, facecolors="none", edgecolors="red", linewidths=2)

    ax.set_title(f"Historical trends — {ratio_name} ({basis}) [REAL data]")
    ax.set_xlabel("financial year")
    ax.set_ylabel(ratio_name)
    ax.legend(fontsize=7, ncol=2, loc="best")
    ax.text(
        0.01,
        0.98,
        "Red circles mark peer-relative anomalies; REAL data only",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        color="dimgray",
    )
    path = out_dir / f"historical_trend_{ratio_name}_{basis}.png"
    _save(fig, path)
    return path


def plot_synthetic_overview(synthetic_rows: list[dict[str, str]], out_dir: Path) -> Path:
    labels = [r["test_id"].replace("SYN_", "") for r in synthetic_rows]
    colors = ["#54A24B" if r["test_result"] == "pass" else "#E45756" for r in synthetic_rows]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.bar(range(len(labels)), [1] * len(labels), color=colors)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax.set_yticks([])
    ax.set_title("SYNTHETIC test outcomes (green=pass, red=fail) — not real companies")
    path = out_dir / "synthetic_test_outcomes.png"
    _save(fig, path)
    return path


def generate_all_figures(
    results: list[dict[str, str]],
    comparison_rows: list[dict[str, str]],
    synthetic_rows: list[dict[str, str]],
    out_dir: Path,
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    paths.append(plot_sector_year_boxplots(comparison_rows, out_dir, "gross_profit_margin"))
    paths.append(plot_sector_year_boxplots(comparison_rows, out_dir, "net_profit_margin"))
    paths.append(plot_anomaly_heatmap(results, out_dir))
    paths.append(plot_method_agreement(results, out_dir))
    paths.extend(plot_company_vs_peers(results, comparison_rows, out_dir))
    paths.append(plot_historical_trends(results, comparison_rows, out_dir))
    paths.append(plot_synthetic_overview(synthetic_rows, out_dir))
    return [str(p) for p in paths]
