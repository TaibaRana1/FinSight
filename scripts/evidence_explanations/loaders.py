"""Read-only loaders for Phase 6–8 CSVs."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    # Stable union of keys preserving first-row order then extras
    fields: list[str] = list(rows[0].keys())
    seen = set(fields)
    for row in rows[1:]:
        for k in row:
            if k not in seen:
                fields.append(k)
                seen.add(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") for k in fields})


def load_phase_inputs(root: Path) -> dict[str, Any]:
    p6 = root / "data" / "processed" / "phase6"
    p7 = root / "data" / "processed" / "phase7"
    p8 = root / "data" / "processed" / "phase8"
    return {
        "observations": read_csv(p6 / "financial_observations.csv"),
        "ratios": read_csv(p6 / "financial_ratios.csv"),
        "companies": read_csv(p6 / "companies.csv"),
        "peer_results": read_csv(p7 / "peer_anomaly_results.csv"),
        "cross_results": read_csv(p8 / "cross_statement_results.csv"),
        "paths": {"phase6": p6, "phase7": p7, "phase8": p8},
    }


def index_observations_by_id(
    observations: list[dict[str, str]],
) -> dict[str, dict[str, str]]:
    return {r["observation_id"]: r for r in observations if r.get("observation_id")}


def index_observations_by_key(
    observations: list[dict[str, str]],
) -> dict[tuple[str, str, str, str], dict[str, str]]:
    """
    (company_id, financial_year, reporting_basis, metric_name) -> current available row.
    Prefers available absolute-PKR rows; first wins then higher confidence.
    """
    out: dict[tuple[str, str, str, str], dict[str, str]] = {}
    for row in observations:
        if row.get("period_designation") != "current":
            continue
        key = (
            row["company_id"],
            str(row["financial_year"]),
            row["reporting_basis"],
            row["metric_name"],
        )
        if key not in out:
            out[key] = row
            continue
        # Prefer available over non-available
        prev = out[key]
        if prev.get("availability_status") != "available" and row.get(
            "availability_status"
        ) == "available":
            out[key] = row
            continue
        try:
            if float(row.get("extraction_confidence") or 0) > float(
                prev.get("extraction_confidence") or 0
            ):
                if row.get("availability_status") == prev.get("availability_status"):
                    out[key] = row
        except ValueError:
            pass
    return out


def index_ratios(
    ratios: list[dict[str, str]],
) -> dict[tuple[str, str, str, str], dict[str, str]]:
    """(company_id, year, basis, ratio_name) -> ratio row."""
    out: dict[tuple[str, str, str, str], dict[str, str]] = {}
    for row in ratios:
        key = (
            row["company_id"],
            str(row["financial_year"]),
            row["reporting_basis"],
            row["ratio_name"],
        )
        out[key] = row
    return out
