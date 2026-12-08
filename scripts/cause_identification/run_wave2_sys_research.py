"""SYS Causes Wave 2 research into an isolated batch3_sys tree.

Honest coverage rules:
- Stage B Causes Phase 1–2 run on available SYS tracks (thin history expected).
- Mid-2 cleaned/metrics + SBP FSA + AR report text are inventoried for temporal
  coverage beyond Stage B FY2023–2024.
- Documentary snippets are copied only when grounded in available text/artefacts.
- Does NOT write into frozen Tier A phase folders.
- Does NOT enable dossier Causes lane for SYS.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from cause_identification.engine import run_phase1_pipeline  # noqa: E402
from cause_identification.phase2.anomaly_detection_service import detect_anomalies  # noqa: E402
from cause_identification.phase2.anomaly_output_repository import (  # noqa: E402
    write_phase2_outputs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = (
    REPO_ROOT / "data" / "cause_identification" / "wave2" / "batch3_sys"
).resolve()
FROZEN_PHASE1 = (REPO_ROOT / "data" / "cause_identification" / "phase1").resolve()
FROZEN_PHASE2 = (REPO_ROOT / "data" / "cause_identification" / "phase2").resolve()
MID2_ROOT = (REPO_ROOT / "FinSight Final iteration" / "data").resolve()

# Audit best_basis for Stage B Causes eligibility is unconsolidated; also probe consolidated.
SYS_TRACKS = {
    "SYS": "unconsolidated",
}

SBP_ITEM_MAP = {
    "Sales": "revenue_proxy",
    "Net sales": "revenue_proxy",
    "Gross sales": "revenue_proxy",
    "Cost of sales": "cost_of_sales_proxy",
    "Gross profit": "gross_profit_proxy",
    "Operating profit / (loss) before finance cost & other income": "operating_profit_proxy",
    "Profit / (loss) before taxation": "profit_before_tax_proxy",
    "Profit / (loss) after taxation": "profit_after_tax_proxy",
    "3. Trade Debt / accounts receivables": "trade_receivables_proxy",
    "1. Cash & bank balance": "cash_proxy",
    "1. Long term borrowings": "long_term_borrowings_proxy",
    "B. Current Assets (B1+B2+B3+B4+B5+B6)": "current_assets_proxy",
    "Total Assets (A+B) / Equity & Liabilities (C+D+E)": "total_assets_proxy",
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fingerprint_frozen() -> dict[str, str]:
    out: dict[str, str] = {}
    for folder, names in (
        (FROZEN_PHASE1, ("summary.json", "financial_change_results.json", "phase1_full_results.json")),
        (FROZEN_PHASE2, ("summary.json", "anomaly_results.json", "phase2_full_results.json")),
    ):
        for name in names:
            path = folder / name
            if path.is_file():
                out[f"{folder.name}/{name}"] = _sha256(path)
    return out


def _fy_label_to_int(label: str) -> int | None:
    m = re.search(r"(\d{2,4})$", str(label))
    if not m:
        return None
    raw = m.group(1)
    if len(raw) == 2:
        return 2000 + int(raw)
    return int(raw)


def inventory_sources() -> dict[str, Any]:
    sources: dict[str, Any] = {
        "stage_b_corrected_observations": str(
            REPO_ROOT
            / "data"
            / "processed"
            / "phase15_dataset_remediation"
            / "stage_b"
            / "corrected_observations.csv"
        ),
        "mid2_company_years": {},
        "mid2_metrics": {},
        "sbp_fsa": {},
        "report_texts": {},
        "raw_extracts": {},
        "pdfs_found": [],
    }

    companies = MID2_ROOT / "companies" / "SYS"
    if companies.is_dir():
        for fy_dir in sorted(companies.iterdir()):
            if not fy_dir.is_dir():
                continue
            files = sorted(p.name for p in fy_dir.iterdir() if p.is_file())
            sources["mid2_company_years"][fy_dir.name] = {
                "path": str(fy_dir.relative_to(REPO_ROOT)).replace("\\", "/"),
                "files": files,
            }

    for name in ("SYS_metrics.json", "SYS_mid2_pipeline_summary.json"):
        p = MID2_ROOT / "metrics" / name
        if p.is_file():
            doc = json.loads(p.read_text(encoding="utf-8"))
            sources["mid2_metrics"][name] = {
                "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "periods": list((doc.get("metrics_by_period") or {}).keys()),
                "current_period": doc.get("current_period"),
                "prior_period": doc.get("prior_period"),
                "headline_fy2025": doc.get("headline_fy2025"),
            }

    for edition in ("FY19_FY24", "FY20_FY25"):
        p = MID2_ROOT / "independent_sources" / "sbp_fsa" / edition / "SYS.json"
        if p.is_file():
            doc = json.loads(p.read_text(encoding="utf-8"))
            sources["sbp_fsa"][edition] = {
                "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "fiscal_years": doc.get("fiscal_years"),
                "basis": doc.get("basis"),
                "scale": doc.get("scale"),
                "unit_statement": doc.get("unit_statement"),
            }

    for rel in (
        Path("companies") / "SYS" / "FY2023" / "SYS_FY2023_report.txt",
        Path("companies") / "SYS" / "FY2024" / "SYS_FY2024_report.txt",
        Path("reports") / "generated" / "SYS_FY2025_report.txt",
    ):
        p = MID2_ROOT / rel
        if p.is_file():
            sources["report_texts"][str(rel).replace("\\", "/")] = {
                "path": str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "bytes": p.stat().st_size,
            }

    raw = MID2_ROOT / "raw" / "SYS"
    if raw.is_dir():
        extracts = sorted(raw.glob("Annual_Report*"))
        sources["raw_extracts"] = {
            "path": str(raw.relative_to(REPO_ROOT)).replace("\\", "/"),
            "extract_count": len(extracts),
            "sample": [p.name for p in extracts[:12]],
        }

    for p in (REPO_ROOT).glob("**/SYS/**/*.pdf"):
        try:
            sources["pdfs_found"].append(str(p.relative_to(REPO_ROOT)).replace("\\", "/"))
        except ValueError:
            continue
        if len(sources["pdfs_found"]) >= 20:
            break

    return sources


def mid2_period_changes() -> list[dict[str, Any]]:
    """YoY changes from Mid-2 cleaned period fields (evidence-bearing, not Stage B)."""
    rows: list[dict[str, Any]] = []
    companies = MID2_ROOT / "companies" / "SYS"
    # Prefer FY2024 cleaned which includes FY2024 current + FY2023 comparative.
    for fy in ("FY2024", "FY2023"):
        path = companies / fy / f"SYS_{fy}_cleaned.json"
        if not path.is_file():
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        periods = doc.get("periods") or {}
        labels = sorted(periods.keys())
        # Pair consecutive fiscal years present in this file.
        year_map: dict[int, dict[str, Any]] = {}
        for label, pdata in periods.items():
            y = _fy_label_to_int(label)
            if y is None:
                continue
            fields = (pdata or {}).get("fields") or {}
            year_map[y] = fields
        years = sorted(year_map)
        for i in range(1, len(years)):
            prev_y, cur_y = years[i - 1], years[i]
            prev_fields, cur_fields = year_map[prev_y], year_map[cur_y]
            metrics = sorted(set(prev_fields) | set(cur_fields))
            for metric in metrics:
                a = prev_fields.get(metric) or {}
                b = cur_fields.get(metric) or {}
                av, bv = a.get("value"), b.get("value")
                if av is None or bv is None:
                    rows.append(
                        {
                            "source": "mid2_cleaned",
                            "source_file": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
                            "company_id": "SYS",
                            "reporting_basis": doc.get("basis") or "consolidated",
                            "metric": metric,
                            "previous_financial_year": prev_y,
                            "financial_year": cur_y,
                            "previous_value": av,
                            "current_value": bv,
                            "status": "INSUFFICIENT_DATA",
                            "previous_evidence_id": a.get("evidence_id"),
                            "current_evidence_id": b.get("evidence_id"),
                            "previous_pdf_page": a.get("pdf_page"),
                            "current_pdf_page": b.get("pdf_page"),
                            "note": "Missing value on one endpoint; not classified as anomaly.",
                        }
                    )
                    continue
                abs_chg = float(bv) - float(av)
                pct = (abs_chg / abs(float(av))) if float(av) != 0 else None
                rows.append(
                    {
                        "source": "mid2_cleaned",
                        "source_file": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
                        "company_id": "SYS",
                        "reporting_basis": doc.get("basis") or "consolidated",
                        "metric": metric,
                        "previous_financial_year": prev_y,
                        "financial_year": cur_y,
                        "previous_value": float(av),
                        "current_value": float(bv),
                        "absolute_change": abs_chg,
                        "percentage_change": pct,
                        "status": "OBSERVED_CHANGE",
                        "previous_evidence_id": a.get("evidence_id"),
                        "current_evidence_id": b.get("evidence_id"),
                        "previous_observation_id": a.get("observation_id"),
                        "current_observation_id": b.get("observation_id"),
                        "previous_pdf_page": a.get("pdf_page"),
                        "current_pdf_page": b.get("pdf_page"),
                        "previous_pdf_path": a.get("pdf_path"),
                        "current_pdf_path": b.get("pdf_path"),
                        "classification_note": (
                            "Meaningful financial change observed with Mid-2 evidence refs. "
                            "NOT a Stage B Phase-2 anomaly classification — Stage B history "
                            "remains thin for robust modified-z baselines."
                        ),
                    }
                )
        # Only need the richest cleaned file once pairs are extracted.
        if rows:
            break
    return rows


def sbp_series_changes() -> list[dict[str, Any]]:
    path = MID2_ROOT / "independent_sources" / "sbp_fsa" / "FY20_FY25" / "SYS.json"
    if not path.is_file():
        return []
    doc = json.loads(path.read_text(encoding="utf-8"))
    scale = float(doc.get("scale") or 1.0)
    items = ((doc.get("content") or {}).get("items")) or []
    out: list[dict[str, Any]] = []
    for item in items:
        name = item.get("item")
        mapped = SBP_ITEM_MAP.get(name)
        if not mapped:
            # Also fuzzy match Sales / Profit after taxation variants
            low = (name or "").lower()
            if "sales" == low or low.startswith("net sales"):
                mapped = "revenue_proxy"
            elif "profit / (loss) after taxation" in low:
                mapped = "profit_after_tax_proxy"
            elif "gross profit" == low:
                mapped = "gross_profit_proxy"
            else:
                continue
        values = item.get("values") or {}
        years = []
        for lab, cell in values.items():
            y = _fy_label_to_int(lab)
            if y is None or not isinstance(cell, dict) or cell.get("value") is None:
                continue
            years.append((y, lab, float(cell["value"]) * scale, cell.get("cell")))
        years.sort()
        for i in range(1, len(years)):
            py, plab, pv, pcell = years[i - 1]
            cy, clab, cv, ccell = years[i]
            abs_chg = cv - pv
            pct = (abs_chg / abs(pv)) if pv != 0 else None
            out.append(
                {
                    "source": "sbp_fsa_FY20_FY25",
                    "source_file": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
                    "company_id": "SYS",
                    "reporting_basis": doc.get("basis") or "unconsolidated",
                    "sbp_item": name,
                    "metric_proxy": mapped,
                    "previous_financial_year": py,
                    "financial_year": cy,
                    "previous_label": plab,
                    "current_label": clab,
                    "previous_value_pkr": pv,
                    "current_value_pkr": cv,
                    "absolute_change": abs_chg,
                    "percentage_change": pct,
                    "scale_applied": scale,
                    "previous_cell": pcell,
                    "current_cell": ccell,
                    "status": "EXTERNAL_SERIES_CHANGE",
                    "classification_note": (
                        "SBP FSA independent series change. Useful for temporal coverage "
                        "beyond Stage B, but NOT ingested into Stage B observation IDs "
                        "and NOT promoted to dossier Causes findings."
                    ),
                }
            )
    return out


def documentary_snippets(changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pull short grounded snippets from available report texts for large observed changes."""
    texts: list[tuple[str, str]] = []
    for rel in (
        Path("companies") / "SYS" / "FY2024" / "SYS_FY2024_report.txt",
        Path("companies") / "SYS" / "FY2023" / "SYS_FY2023_report.txt",
        Path("reports") / "generated" / "SYS_FY2025_report.txt",
    ):
        p = MID2_ROOT / rel
        if p.is_file():
            texts.append(
                (
                    str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                    p.read_text(encoding="utf-8", errors="ignore"),
                )
            )

    keywords = {
        "Revenue": ["revenue", "sales", "contracts with customers"],
        "GrossProfit": ["gross profit", "gross margin"],
        "NetIncome": ["profit for the year", "net profit", "profit after"],
        "OperatingProfit": ["operating profit"],
        "CurrentAssets": ["current assets"],
        "CurrentLiabilities": ["current liabilities"],
        "TotalAssets": ["total assets"],
        "TotalEquity": ["total equity", "shareholders"],
    }
    findings: list[dict[str, Any]] = []
    large = [
        c
        for c in changes
        if c.get("status") == "OBSERVED_CHANGE"
        and c.get("percentage_change") is not None
        and abs(float(c["percentage_change"])) >= 0.15
    ]
    for ch in large:
        metric = ch.get("metric") or ""
        keys = keywords.get(metric, [metric.lower()])
        matched = []
        for path, text in texts:
            low = text.lower()
            for kw in keys:
                idx = low.find(kw.lower())
                if idx < 0:
                    continue
                start = max(0, idx - 120)
                end = min(len(text), idx + 220)
                snippet = re.sub(r"\s+", " ", text[start:end]).strip()
                matched.append(
                    {
                        "source_text_path": path,
                        "keyword": kw,
                        "snippet": snippet,
                    }
                )
                break
        findings.append(
            {
                "company_id": "SYS",
                "metric": metric,
                "financial_year": ch.get("financial_year"),
                "previous_financial_year": ch.get("previous_financial_year"),
                "percentage_change": ch.get("percentage_change"),
                "absolute_change": ch.get("absolute_change"),
                "evidence_ids": [
                    ch.get("previous_evidence_id"),
                    ch.get("current_evidence_id"),
                ],
                "documentary_status": (
                    "SNIPPETS_FOUND" if matched else "INSUFFICIENT_DOCUMENTARY_EVIDENCE"
                ),
                "snippets": matched[:3],
                "honesty_note": (
                    "Snippets are contextual only. They are not asserted as causal "
                    "explanations of the metric change."
                ),
            }
        )
    return findings


def main() -> int:
    before = fingerprint_frozen()
    phase1_dir = OUT_ROOT / "phase1"
    phase2_dir = OUT_ROOT / "phase2"
    research_dir = OUT_ROOT / "research"
    validation_dir = OUT_ROOT / "validation"
    for d in (phase1_dir, phase2_dir, research_dir, validation_dir):
        d.mkdir(parents=True, exist_ok=True)

    sources = inventory_sources()
    (research_dir / "source_inventory.json").write_text(
        json.dumps(sources, indent=2) + "\n", encoding="utf-8"
    )

    # Stage B Causes Phase 1–2 on SYS unconsolidated (audit best track).
    phase1 = run_phase1_pipeline(
        write_outputs=True,
        output_dir=phase1_dir,
        company_tracks=SYS_TRACKS,
        phase_label="cause_identification_wave2_batch3_sys_phase1",
    )
    changes = phase1["financial_changes"]
    phase2_payload = detect_anomalies(changes, verify_freeze=False)
    phase2_payload["wave2"] = {
        "batch": "batch3_sys",
        "company_tracks": SYS_TRACKS,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Thin Stage B history; expect high INSUFFICIENT_HISTORY. "
            "Not dossier-integrated."
        ),
    }
    if "anomaly_records" in phase2_payload and "records" not in phase2_payload:
        phase2_payload["records"] = phase2_payload["anomaly_records"]
    write_phase2_outputs(phase2_payload, output_dir=phase2_dir)

    mid2_changes = mid2_period_changes()
    sbp_changes = sbp_series_changes()
    docs = documentary_snippets(mid2_changes)

    (research_dir / "mid2_observed_changes.json").write_text(
        json.dumps({"count": len(mid2_changes), "rows": mid2_changes}, indent=2) + "\n",
        encoding="utf-8",
    )
    (research_dir / "sbp_fsa_series_changes.json").write_text(
        json.dumps({"count": len(sbp_changes), "rows": sbp_changes}, indent=2) + "\n",
        encoding="utf-8",
    )
    (research_dir / "documentary_snippets.json").write_text(
        json.dumps({"count": len(docs), "findings": docs}, indent=2) + "\n",
        encoding="utf-8",
    )

    class_counts = phase2_payload.get("classification_counts") or {}
    records = phase2_payload.get("records") or phase2_payload.get("anomaly_records") or []
    priority = [r for r in records if r.get("classification") in {"ANOMALOUS", "WATCH"}]
    insuff = [r for r in records if r.get("classification") == "INSUFFICIENT_HISTORY"]

    research_status = {
        "company_id": "SYS",
        "dossier_cause_lane_enabled": False,
        "stage_b_phase1_2_status": "completed_with_honest_insufficient_history"
        if insuff and not priority
        else (
            "completed_with_mixed_classifications"
            if priority
            else "completed_with_no_priority_findings"
        ),
        "stage_b_years": sorted(
            {int(r["financial_year"]) for r in changes if r.get("financial_year") is not None}
        ),
        "stage_b_classification_counts": class_counts,
        "stage_b_priority_anomalies": len(priority),
        "stage_b_insufficient_history": len(insuff),
        "mid2_observed_changes": len(
            [r for r in mid2_changes if r.get("status") == "OBSERVED_CHANGE"]
        ),
        "mid2_insufficient_data_rows": len(
            [r for r in mid2_changes if r.get("status") == "INSUFFICIENT_DATA"]
        ),
        "sbp_external_series_change_rows": len(sbp_changes),
        "documentary_findings": {
            "with_snippets": sum(
                1 for d in docs if d.get("documentary_status") == "SNIPPETS_FOUND"
            ),
            "insufficient_documentary_evidence": sum(
                1
                for d in docs
                if d.get("documentary_status") == "INSUFFICIENT_DOCUMENTARY_EVIDENCE"
            ),
        },
        "remaining_gaps": [
            "Stage B corrected_observations only cover SYS FY2023–FY2024 (both bases).",
            "Robust Phase-2 modified-z baselines generally need ≥3 comparable years on-track.",
            "SBP FSA FY19–FY25 improves temporal coverage but is an external series (scale/basis) and is not Stage B observation-linked.",
            "Mid-2 cleaned SYS currently exposes consolidated FY2022 comparative + FY2023/FY2024 (and metrics headline FY2025) — not a drop-in Causes Phase 1–6 freeze without Stage B ingest.",
            "Local SYS annual PDFs were not found in-repo at research time; Mid-2 artefacts reference expansion PDF paths that may be external to this checkout.",
        ],
        "honesty_rules_applied": [
            "Never mark unresearched as completed.",
            "Distinguish insufficient historical data from completed-with-no-findings.",
            "Do not fabricate causes; documentary snippets are contextual only.",
            "Do not enable SYS Causes dossier lane until Stage B coverage + Phases 3–6 are genuinely complete.",
        ],
    }
    (research_dir / "research_status.json").write_text(
        json.dumps(research_status, indent=2) + "\n", encoding="utf-8"
    )

    after = fingerprint_frozen()
    validation = {
        "batch": "batch3_sys",
        "companies": SYS_TRACKS,
        "phase1_summary": phase1.get("summary"),
        "phase2_classification_counts": class_counts,
        "research_status": research_status,
        "frozen_tier_a_untouched": before == after,
        "frozen_fingerprints_before": before,
        "frozen_fingerprints_after": after,
        "artefact_roots": {
            "phase1": str(phase1_dir),
            "phase2": str(phase2_dir),
            "research": str(research_dir),
        },
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dossier_integration": "not_integrated — SYS Causes lane remains false",
    }
    (validation_dir / "sys_research_validation.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation, indent=2))
    if before != after:
        raise SystemExit("FATAL: frozen Tier A artefacts changed during SYS research")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
