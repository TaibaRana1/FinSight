"""
Build Phase 13 derived ratios and temporal metrics from expanded observations.

Writes under data/processed/phase13/derived/ only — does not modify expanded/ or phase6/.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from prepare_phase6_canonical_datasets import build_ratios, build_temporal  # noqa: E402

from phase13.io_util import read_csv, write_csv  # noqa: E402


def _normalize_obs(row: dict[str, str]) -> dict[str, Any]:
    """Ensure fields expected by Phase 6 builders."""
    out = dict(row)
    # peer_sector on expanded obs already holds industry key for multi-industry rows
    if not out.get("peer_sector"):
        out["peer_sector"] = out.get("sector") or out.get("industry") or ""
    if not out.get("sector"):
        out["sector"] = out.get("peer_sector") or ""
    if not out.get("company_name"):
        out["company_name"] = out.get("ticker") or out.get("company_id") or ""
    if "extraction_confidence" not in out or out.get("extraction_confidence") in (None, ""):
        out["extraction_confidence"] = "0"
    # financial_year as int-compatible string already
    return out


def prepare_derived_inputs(root: Path) -> dict[str, Path]:
    expanded = root / "data" / "processed" / "expanded"
    out_dir = root / "data" / "processed" / "phase13" / "derived"
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_obs = read_csv(expanded / "financial_observations.csv")
    obs = [_normalize_obs(r) for r in raw_obs]

    # Restrict analytic inputs to absolute-PKR usable current rows when building ratios/temporal
    # build_ratios already filters period_designation==current; pick_metric checks availability.
    ratios = build_ratios(obs)
    # Ensure peer_sector populated from industry/sector for expansion firms
    for r in ratios:
        if not r.get("peer_sector"):
            r["peer_sector"] = r.get("sector") or ""
        r["dataset_source"] = "phase13_derived_from_expanded"
        r["financial_year"] = str(r["financial_year"])

    temporal = build_temporal(obs)
    for t in temporal:
        if not t.get("peer_sector"):
            t["peer_sector"] = t.get("sector") or ""
        t["dataset_source"] = "phase13_derived_from_expanded"
        t["financial_year"] = str(t["financial_year"])
        t["prior_financial_year"] = str(t["prior_financial_year"])

    ratio_path = out_dir / "financial_ratios.csv"
    temporal_path = out_dir / "temporal_metrics.csv"
    obs_path = out_dir / "observations_pointer.txt"

    write_csv(ratio_path, ratios)
    write_csv(temporal_path, temporal)
    obs_path.write_text(
        str((expanded / "financial_observations.csv").relative_to(root)).replace("\\", "/")
        + "\n",
        encoding="utf-8",
    )

    available = sum(1 for r in ratios if r.get("calculation_status") == "available")
    companies = sorted({r["company_id"] for r in ratios if r.get("calculation_status") == "available"})
    summary = [
        {
            "metric": "ratio_rows_total",
            "value": str(len(ratios)),
            "detail": "",
        },
        {
            "metric": "ratio_rows_available",
            "value": str(available),
            "detail": "",
        },
        {
            "metric": "companies_with_available_ratio",
            "value": str(len(companies)),
            "detail": ";".join(companies),
        },
        {
            "metric": "temporal_rows_total",
            "value": str(len(temporal)),
            "detail": "",
        },
        {
            "metric": "temporal_rows_available",
            "value": str(sum(1 for t in temporal if t.get("calculation_status") == "available")),
            "detail": "",
        },
    ]
    write_csv(out_dir / "derive_summary.csv", summary)
    return {
        "ratios": ratio_path,
        "temporal": temporal_path,
        "observations": expanded / "financial_observations.csv",
        "summary": out_dir / "derive_summary.csv",
    }
