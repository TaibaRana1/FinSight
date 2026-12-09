"""Read-only Mid-2 (FinSight Final iteration) loaders for the Flask UI.

Serves completed pipeline JSON/TXT for one company-year at a time. It does not run the
pipeline itself (see ``report_jobs.py``). It exposes reference verification (primary; each
claim is either ``independent`` or ``limited_independence``), generation closed-loop
verification, value_basis, restatement differences, and the
data-quality and provenance view for Stage B companies.

* SYS FY2025 is the curated reference bundle (legacy ``SYS_*`` files).
* Any other company-year is read from ``FinSight Final iteration/data/companies/<T>/<P>/``.
  The bundle is checked to belong to the requested ticker and period. A mismatch is an
  error, never a silent fallback to SYS.
"""
from __future__ import annotations

import copy
import html
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
FFI = ROOT / "FinSight Final iteration"
DATA = FFI / "data"
COMPANIES = DATA / "companies"
REGISTRY_JSON = COMPANIES / "eligibility_registry.json"
DEFAULT_TICKER = "SYS"
DEFAULT_PERIOD = "FY2025"
_TICKER_RE = re.compile(r"^[A-Z0-9]{1,12}$")
_PERIOD_RE = re.compile(r"^FY20\d{2}$")

REPORT_TXT = DATA / "reports" / "generated" / "SYS_FY2025_report.txt"
REPORT_JSON = DATA / "reports" / "generated" / "SYS_FY2025_report.json"
CLAIMS_JSON = DATA / "claims" / "SYS_FY2025_claims.json"
CLEAN_JSON = DATA / "clean" / "SYS_cleaned.json"
METRICS_JSON = DATA / "metrics" / "SYS_metrics.json"
VERIFY_JSON = DATA / "verification" / "SYS_FY2025_verification.json"
INDEPENDENT_VERIFY_JSON = DATA / "verification" / "SYS_FY2025_independent_verification.json"
REFERENCE_JSON = DATA / "reference" / "SYS_independent_reference.json"

REQUIRED = (REPORT_TXT, CLAIMS_JSON, CLEAN_JSON, METRICS_JSON, VERIFY_JSON)

STATUS_COLORS = {
    "Supported": "#34d399",
    "Contradicted": "#fb7185",
    "Unverifiable": "#fbbf24",
}
STATUS_BG = {
    "Supported": "#123529",
    "Contradicted": "#3b1a22",
    "Unverifiable": "#3a3117",
}


class BundleRequestError(ValueError):
    """Malformed or unsupported company/period request (HTTP 400/422)."""


class BundleNotGenerated(FileNotFoundError):
    """The company-year is eligible but its report has not been generated yet (HTTP 404)."""


class BundleMismatch(RuntimeError):
    """Files on disk describe a different company or period than requested."""


def normalise_request(company: str | None, period: str | None) -> tuple[str, str]:
    ticker = (company or DEFAULT_TICKER).strip().upper()
    if not _TICKER_RE.match(ticker):
        raise BundleRequestError(f"Invalid company ticker: {company!r}")
    default_period = DEFAULT_PERIOD if ticker == DEFAULT_TICKER else ""
    period_u = (period or default_period).strip().upper()
    if not period_u:
        raise BundleRequestError(f"A reporting period (e.g. FY2025) is required for {ticker}")
    if not _PERIOD_RE.match(period_u):
        raise BundleRequestError(f"Invalid period: {period!r} (expected e.g. FY2025)")
    return ticker, period_u


def is_legacy(ticker: str, period: str) -> bool:
    return ticker == DEFAULT_TICKER and period == DEFAULT_PERIOD


def bundle_paths(ticker: str = DEFAULT_TICKER, period: str = DEFAULT_PERIOD) -> dict[str, Path]:
    if is_legacy(ticker, period):
        return {
            "report_txt": REPORT_TXT,
            "report_json": REPORT_JSON,
            "claims": CLAIMS_JSON,
            "cleaned": CLEAN_JSON,
            "metrics": METRICS_JSON,
            "verification": VERIFY_JSON,
            "independent_verification": INDEPENDENT_VERIFY_JSON,
            "pdf_verification": DATA / "verification" / "SYS_FY2025_pdf_verification.json",
            "reference": REFERENCE_JSON,
            "raw": DATA / "raw" / "SYS" / "SYS_annual.json",
            "validation": DATA / "clean" / "SYS_validation.json",
            "manifest": DATA / "metrics" / "SYS_mid2_pipeline_summary.json",
        }
    base = COMPANIES / ticker / period
    stem = f"{ticker}_{period}"
    return {
        "report_txt": base / f"{stem}_report.txt",
        "report_json": base / f"{stem}_report.json",
        "claims": base / f"{stem}_claims.json",
        "cleaned": base / f"{stem}_cleaned.json",
        "metrics": base / f"{stem}_metrics.json",
        "verification": base / f"{stem}_verification.json",
        "independent_verification": base / f"{stem}_independent_verification.json",
        "pdf_verification": base / f"{stem}_pdf_verification.json",
        "reference": base / f"{stem}_independent_reference.json",
        "raw": base / f"{stem}_annual.json",
        "validation": base / f"{stem}_validation.json",
        "manifest": base / "run_manifest.json",
    }


def _required_paths(ticker: str, period: str) -> list[Path]:
    paths = bundle_paths(ticker, period)
    return [paths[k] for k in ("report_txt", "claims", "cleaned", "metrics", "verification")]


def available(ticker: str = DEFAULT_TICKER, period: str = DEFAULT_PERIOD) -> bool:
    return all(path.exists() for path in _required_paths(ticker, period))


def missing_files(ticker: str = DEFAULT_TICKER, period: str = DEFAULT_PERIOD) -> list[str]:
    return [path.name for path in _required_paths(ticker, period) if not path.exists()]


def load_registry() -> dict[str, Any]:
    if not REGISTRY_JSON.exists():
        return {"entries": [], "companies": [], "missing": True}
    return _load_registry_cached(REGISTRY_JSON.stat().st_mtime)


@lru_cache(maxsize=2)
def _load_registry_cached(_mtime: float) -> dict[str, Any]:
    return json.loads(REGISTRY_JSON.read_text(encoding="utf-8"))


def registry_entry(ticker: str, period: str) -> dict[str, Any] | None:
    for entry in load_registry().get("entries") or []:
        if entry.get("ticker") == ticker and entry.get("period") == period:
            return entry
    return None


def eligible_companies() -> dict[str, Any]:
    """Dropdown payload: eligible companies, their years, tiers and generation state."""
    registry = load_registry()
    companies = []
    for company in registry.get("companies") or []:
        years = []
        for year in company.get("years") or []:
            ticker, period = company["ticker"], year["period"]
            years.append({
                **year,
                "generated": available(ticker, period),
                "legacy_reference": is_legacy(ticker, period),
            })
        if not years:
            continue
        years.sort(key=lambda y: y["period"], reverse=True)
        companies.append({
            "ticker": company["ticker"],
            "name": company.get("name"),
            "sector": company.get("sector"),
            "best_tier": company.get("best_tier"),
            "eligible_report_years": len(years),
            "years": years,
            "excluded_years": company.get("excluded_years") or [],
        })
    excluded = [
        {"ticker": c["ticker"], "name": c.get("name"), "excluded_years": c.get("excluded_years")}
        for c in registry.get("companies") or [] if not c.get("years")
    ]
    return {
        "companies": companies,
        "excluded_companies": excluded,
        "counts": registry.get("counts"),
        "tier_definitions": registry.get("tier_definitions"),
        "dimension_definitions": registry.get("dimension_definitions"),
        "registry_generated_at": registry.get("generated_at"),
        "default": {"company": DEFAULT_TICKER, "period": DEFAULT_PERIOD},
    }


def pdf_allowlist() -> set[str]:
    """Every evidence PDF path cited by the registry (the only PDFs the UI may open)."""
    allowed: set[str] = set()
    for entry in load_registry().get("entries") or []:
        for obs in entry.get("evidence_observations") or []:
            if obs.get("pdf_path"):
                allowed.add(str(obs["pdf_path"]).replace("\\", "/"))
    return allowed | curated_pdf_paths()


def curated_pdf_paths() -> set[str]:
    """Annual reports cited by the curated SYS dataset (FinSight Final iteration/data/...)."""
    try:
        raw = json.loads((DATA / "raw" / "SYS" / "SYS_annual.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    out = set()
    for src in (raw.get("sources") or {}).values():
        path = str((src or {}).get("file") or "").replace("\\", "/")
        if path.startswith("data/") and path.lower().endswith(".pdf") and ".." not in path:
            out.add(path)
    return out


def pdf_url(pdf_path: str | None, page: Any) -> str | None:
    if not pdf_path:
        return None
    url = "/api/evidence/pdf?path=" + quote(str(pdf_path).replace("\\", "/"), safe="/")
    if page:
        url += f"#page={page}"
    return url


def fmt_claim_value(value: Any, unit: str) -> str:
    if value is None:
        return "—"
    u = (unit or "").lower()
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if u in {"%", "percent"}:
        return f"{number:.2f}%"
    if u in {"x", "ratio"}:
        return f"{number:.2f}x"
    if "billion" in u:
        return f"PKR {number:.2f} billion"
    if "million" in u:
        return f"PKR {number:.2f} million"
    if u == "pkr":
        return f"PKR {number:,.0f}"
    return f"{number}"


def fmt_cleaned_value(value: Any, unit: str) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if (unit or "").upper() == "PKR":
        return f"PKR {number / 1_000_000_000:.2f}B"
    return fmt_claim_value(number, unit or "")


def status_by_evidence(results: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for row in results:
        status = row.get("status") or "Unverifiable"
        for eid in row.get("evidence_ids") or []:
            prev = mapping.get(eid)
            if prev == "Contradicted":
                continue
            if status == "Contradicted" or prev is None:
                mapping[eid] = status
            elif prev == "Unverifiable" and status == "Supported":
                mapping[eid] = status
    return mapping


def highlight_report(report_text: str, evidence_status: dict[str, str]) -> str:
    """Render analyst report text as HTML: bold figures, tables, expandable evidence chips."""
    escaped = html.escape(report_text)

    def eid_repl(match: re.Match) -> str:
        eid = match.group(1)
        status = evidence_status.get(eid, "Unverifiable")
        color = STATUS_COLORS.get(status, "#444")
        bg = STATUS_BG.get(status, "#f5f5f5")
        short = eid if len(eid) <= 18 else eid[:8] + "…" + eid[-6:]
        # Use a focusable span (not <details>) so chips stay valid inside <strong> figure markup.
        return (
            f'<span class="mid2-eid mid2-eid--{status.lower()}" tabindex="0" '
            f'style="background:{bg};color:{color};border-color:{color}55;">'
            f'<span class="mid2-eid__short" title="{html.escape(eid)} · {html.escape(status)}">'
            f'<span class="mid2-eid__mark" aria-hidden="true">▣</span>'
            f"{html.escape(short)}</span>"
            f'<span class="mid2-eid__body" role="tooltip">'
            f"<span><b>Evidence ID</b> {html.escape(eid)}</span>"
            f"<span><b>Status</b> {html.escape(status)}</span>"
            f'<span class="mid2-eid__hint">Cited source figure for this claim.</span>'
            f"</span></span>"
        )

    # Preserve already-escaped <details> blocks from the writer (methodology / catalogue).
    # They were escaped above; restore a narrow allow-list of tags after markdown transform.
    text = escaped
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong class='mid2-num'>\1</strong>", text)
    text = re.sub(
        r"^### (.+)$",
        r"<h4 class='mid2-finding__title'>\1</h4>",
        text,
        flags=re.MULTILINE,
    )
    text = re.sub(
        r"^## (.+)$",
        r"<h3 class='mid2-section__title'>\1</h3>",
        text,
        flags=re.MULTILINE,
    )
    # Evidence IDs are mixed-case (e.g. SYS-FY2025-Revenue).
    text = re.sub(r"\[([A-Za-z0-9_-]+)\]", eid_repl, text)

    # Markdown tables → HTML tables (KPI block).
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if (
            "|" in line
            and i + 1 < len(lines)
            and re.match(r"^[\s|:-]+$", lines[i + 1].replace("&gt;", ">").replace("&lt;", "<"))
        ):
            header = [c.strip() for c in line.split("|") if c.strip()]
            i += 2  # skip separator
            rows: list[list[str]] = []
            while i < len(lines) and "|" in lines[i]:
                rows.append([c.strip() for c in lines[i].split("|") if c.strip()])
                i += 1
            thead = "".join(f"<th>{h}</th>" for h in header)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
            )
            out.append(
                f'<div class="mid2-kpi-wrap"><table class="mid2-kpi"><thead><tr>{thead}</tr></thead>'
                f"<tbody>{tbody}</tbody></table></div>"
            )
            continue
        out.append(line)
        i += 1

    html_body = "<br>\n".join(out)
    # Unescape writer-authored <details>/<summary> so methodology stays expandable.
    html_body = (
        html_body.replace("&lt;details&gt;", "<details class='mid2-expand'>")
        .replace("&lt;/details&gt;", "</details>")
        .replace("&lt;summary&gt;", "<summary>")
        .replace("&lt;/summary&gt;", "</summary>")
    )
    return html_body


def build_evidence_rows(cleaned: dict, metrics: dict) -> list[dict]:
    rows: list[dict] = []
    for record in cleaned.get("records") or []:
        rows.append(
            {
                "kind": "source_fact",
                "evidence_id": record.get("evidence_id"),
                "metric": record.get("metric"),
                "period": record.get("period"),
                "value_display": fmt_cleaned_value(record.get("value"), record.get("unit") or ""),
                "unit": record.get("unit"),
                "source": record.get("source"),
                "pdf_page": record.get("pdf_page"),
                "pdf_url": pdf_url(record.get("pdf_path"), record.get("pdf_page")),
                "value_basis": record.get("value_basis") or "—",
                "provenance": record.get("provenance")
                or ("missing" if record.get("value") is None else "reported"),
                "observation_id": record.get("observation_id"),
                "formula": None,
                "inputs": [],
            }
        )
    entity = metrics.get("entity") or cleaned.get("entity") or DEFAULT_TICKER
    for period, block in (metrics.get("metrics_by_period") or {}).items():
        for metric_name, payload in (block or {}).items():
            rows.append(
                {
                    "kind": "computed_metric",
                    "evidence_id": f"{entity}-{period}-{metric_name}",
                    "metric": metric_name,
                    "period": period,
                    "value_display": fmt_claim_value(
                        payload.get("rounded", payload.get("value")),
                        payload.get("unit") or "",
                    ),
                    "unit": payload.get("unit"),
                    "source": "computed",
                    "pdf_page": None,
                    "value_basis": payload.get("value_basis") or "restated_working",
                    "formula": payload.get("formula"),
                    "inputs": payload.get("inputs") or [],
                }
            )
    dual = metrics.get("dual_basis_fy2024_ratios") or {}
    for basis, block in dual.items():
        for metric_name, payload in (block or {}).items():
            dual_period = payload.get("period") or metrics.get("prior_period") or "FY2024"
            rows.append(
                {
                    "kind": "dual_basis_ratio",
                    "evidence_id": f"{entity}-{dual_period}-{metric_name}-{basis}",
                    "metric": metric_name,
                    "period": dual_period,
                    "value_display": fmt_claim_value(
                        payload.get("rounded", payload.get("value")),
                        payload.get("unit") or "",
                    ),
                    "unit": payload.get("unit"),
                    "source": payload.get("source_document") or "computed",
                    "pdf_page": None,
                    "value_basis": basis,
                    "formula": payload.get("formula"),
                    "inputs": payload.get("inputs") or [],
                }
            )
    return rows


def _summary_from_verification(verification: dict[str, Any] | None) -> dict[str, Any]:
    if not verification:
        return {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unverifiable": 0,
            "trust_score": None,
        }
    results = verification.get("results") or []
    summary = verification.get("summary") or {}
    total = int(summary.get("total_claims") or len(results) or 0)
    supported = int(summary.get("supported") or 0)
    # Claim support rate (supported / claims). Kept under "trust_score" for backward
    # compatibility; it is NOT the report Trust Score, which is bundle["trust"]["trust_score"].
    trust = round(100.0 * supported / total, 1) if total else None
    return {
        "total_claims": summary.get("total_claims", len(results)),
        "supported": summary.get("supported", 0),
        "contradicted": summary.get("contradicted", 0),
        "unverifiable": summary.get("unverifiable", 0),
        "trust_score": trust,
        "claim_support_pct": trust,
        "score_kind": "claim_support_rate",
        "independent_pdf_supported": summary.get("independent_pdf_supported"),
        "independent_pdf_contradicted": summary.get("independent_pdf_contradicted"),
        "mixed_evidence_contradicted": summary.get("mixed_evidence_contradicted"),
        "input_contradicted_unverifiable": summary.get("input_contradicted_unverifiable"),
        "limited_independence_supported": summary.get("limited_independence_supported"),
        "extraction_errors_detected": summary.get("extraction_errors_detected"),
    }


def _verify_rows(results: list[dict]) -> list[dict]:
    verify_rows = []
    for row in results:
        temporal = row.get("temporal_check") or {}
        provenance = row.get("provenance_check") or {}
        verify_rows.append(
            {
                "claim_id": row.get("claim_id"),
                "metric": row.get("metric"),
                "period": row.get("period"),
                "value_basis": row.get("value_basis")
                or provenance.get("claim_value_basis")
                or "—",
                "claimed_display": fmt_claim_value(row.get("claimed_value"), row.get("unit") or ""),
                "verified_display": fmt_claim_value(
                    row.get("verified_value"), row.get("unit") or ""
                ),
                "status": row.get("status"),
                "verification_mode": row.get("verification_mode") or "generation",
                "temporal_ok": bool(temporal.get("passed")),
                "source": row.get("source"),
                "pdf_page": row.get("pdf_page"),
                "evidence_ids": row.get("evidence_ids") or [],
                "reason": row.get("reason"),
                **_pdf_fields(row),
            }
        )
    return verify_rows


INDEPENDENCE_LABELS = {
    "independent_pdf": "Confirmed by PDF re-read (primary source)",
    "limited_independence": "Supported only by Stage B (limited independence)",
    "mixed_evidence": "Contradicted using mixed evidence",
    "unverifiable": "Unverifiable",
}

SOURCE_LABELS = {"pdf": "PDF", "stage_b": "Stage B (not read from PDF)",
                 "mixed": "PDF + Stage B components", "not_read": "not read"}


def _pdf_fields(row: dict[str, Any]) -> dict[str, Any]:
    """PDF re-read details for one claim (empty values when no PDF check was recorded)."""
    pdf = row.get("pdf_verification") or {}
    independence = row.get("independence")
    if row.get("status") == "Contradicted" and independence == "mixed_evidence":
        label = INDEPENDENCE_LABELS["mixed_evidence"]
    elif row.get("status") == "Contradicted" and pdf.get("outcome") == "Contradicted":
        label = "Contradicted (by PDF)"
    elif row.get("status") == "Contradicted":
        label = "Contradicted"
    elif row.get("status") == "Unverifiable" and pdf.get("input_contradicted"):
        label = "Unverifiable (PDF disproves an input)"
    else:
        label = INDEPENDENCE_LABELS.get(independence or "", "No PDF check recorded")
    unit = row.get("unit") or ""
    inputs = pdf.get("inputs") or []
    pages = sorted({(i.get("pdf_path"), i.get("pdf_page")) for i in inputs
                    if i.get("pdf_path") and i.get("pdf_page")}, key=lambda t: (t[0], t[1]))
    return {
        "independence": independence,
        "independence_label": label,
        "pdf_outcome": pdf.get("outcome"),
        "pdf_value_display": fmt_claim_value(pdf.get("pdf_value"), unit) if pdf.get("pdf_value") is not None else "—",
        "mixed_value_display": fmt_claim_value(pdf.get("mixed_value"), unit) if pdf.get("mixed_value") is not None else None,
        "evidence_basis": pdf.get("evidence_basis"),
        "input_contradicted": bool(pdf.get("input_contradicted")),
        "input_sources": [
            {"metric": s.get("metric"), "period": s.get("period"), "source": s.get("source"),
             "source_label": SOURCE_LABELS.get(s.get("source"), s.get("source")),
             "status": s.get("status"), "value_used_pkr": s.get("value_used_pkr"),
             "pdf_value_pkr": s.get("pdf_value_pkr"), "stage_b_value_pkr": s.get("stage_b_value_pkr"),
             "pdf_page": s.get("pdf_page")}
            for s in pdf.get("input_sources") or []],
        "pdf_filename": pdf.get("pdf_filename"),
        "pdf_check_page": pdf.get("pdf_page"),
        "pdf_check_url": pdf_url(pdf.get("pdf_path"), pdf.get("pdf_page")),
        "pdf_sources": [{"file": p.rsplit("/", 1)[-1], "page": pg, "url": pdf_url(p, pg)} for p, pg in pages],
        "pdf_method": pdf.get("method"),
        "pdf_explanation": pdf.get("explanation"),
        "extraction_error_detected": bool(pdf.get("extraction_error_detected")),
    }


def unresolved_rows(results: list[dict]) -> list[dict]:
    out = []
    for row in results or []:
        if row.get("status") in {"Contradicted", "Unverifiable"}:
            out.append(
                {
                    "claim_id": row.get("claim_id"),
                    "metric": row.get("metric"),
                    "period": row.get("period"),
                    "value_basis": row.get("value_basis") or "—",
                    "status": row.get("status"),
                    "verification_mode": row.get("verification_mode") or "—",
                    "reason": row.get("reason"),
                }
            )
    return out


def restatement_diff_rows(reference: dict | None) -> list[dict]:
    if not reference:
        return []
    rows = []
    for diff in reference.get("cross_source_differences_vs_generation") or []:
        rows.append(
            {
                "period": diff.get("period"),
                "metric": diff.get("metric"),
                "generation_restated": diff.get("generation_value"),
                "reference_original": diff.get("reference_value"),
                "delta": diff.get("delta"),
                "status": diff.get("status"),
                "independence": diff.get("independence"),
            }
        )
    return rows


def _dual_basis_summary(metrics: dict) -> dict[str, Any]:
    dual = metrics.get("dual_basis_fy2024_ratios") or {}
    out: dict[str, Any] = {"original": {}, "restated": {}}
    for basis in ("original", "restated"):
        for name, payload in (dual.get(basis) or {}).items():
            out[basis][name] = {
                "rounded": payload.get("rounded"),
                "unit": payload.get("unit"),
                "value_basis": payload.get("value_basis") or basis,
                "source_document": payload.get("source_document"),
            }
    return out


REQUIRED_FIELD_NAMES = (
    "Revenue",
    "CostOfRevenue",
    "GrossProfit",
    "NetIncome",
    "CurrentAssets",
    "CurrentLiabilities",
    "TotalLiabilities",
    "TotalEquity",
)


def _external_module():
    verification = str(FFI / "initial_verification")
    if verification not in sys.path:
        sys.path.insert(0, verification)
    import external_sources  # noqa: WPS433 - FFI module, path added above
    return external_sources


def _external_snapshot_path(ticker: str) -> Path:
    return _external_module().snapshot_path(ticker)


def _multi_source_module():
    _external_module()  # puts initial_verification on sys.path
    import multi_source  # noqa: WPS433 - FFI module, path added above
    return multi_source


def _independent_source_paths(ticker: str) -> dict[str, Path]:
    """Every stored snapshot the independent layer reads for one company (cache signature)."""
    paths = {"external_snapshot": _external_snapshot_path(ticker)}
    try:
        sbp = _multi_source_module().sbp
        paths["sbp_company_map"] = sbp.MAP_PATH
        for edition in sbp.EDITIONS:
            paths[f"sbp_{edition}"] = sbp.snapshot_path(ticker, edition)
    except Exception:  # noqa: BLE001 - a broken layer is reported in the bundle, not here
        pass
    return paths


def _fmt_pkr(value: Any) -> str:
    return fmt_cleaned_value(value, "PKR") if value is not None else "—"


def _display_fields(item: dict[str, Any]) -> None:
    item["primary_value_display"] = _fmt_pkr(item.get("primary_value"))
    item["independent_value_display"] = _fmt_pkr(item.get("independent_value"))
    item["difference_display"] = _fmt_pkr(item.get("difference"))
    item["pct_difference_display"] = (f"{item['pct_difference']:+.2f}%"
                                      if item.get("pct_difference") is not None else "—")


def _external_verification(ticker: str, period: str, cleaned: dict[str, Any]) -> dict[str, Any]:
    """Compare report figures with every stored independent source (no network access).

    Providers: SBP "Financial Statements Analysis" and the PSX Data Portal (multi_source v2).
    A failure here never breaks the report: it is shown as an unavailable source.
    Unavailable values stay None (shown as "—"), never zero.
    """
    ext = _external_module()
    try:
        ingestion = str(FFI / "data_ingestion")
        if ingestion not in sys.path:
            sys.path.insert(0, ingestion)
        import stage_b_loader  # noqa: WPS433

        try:
            rows = stage_b_loader.load_rows()
        except FileNotFoundError:
            rows = ()
        doc = _multi_source_module().verify_report(ticker, period, cleaned, stage_b_rows=rows)
    except Exception as error:  # noqa: BLE001 - shown, never hidden, never fatal
        statuses = getattr(sys.modules.get("multi_source"), "STATUSES", ext.STATUSES)
        doc = {"entity": ticker, "period": period, "method": "multi_source_v2", "results": [],
               "providers": [], "ratios": [], "metric_classification": [],
               "source": {"source_name": "Independent sources (SBP FSA, PSX Data Portal)",
                          "available": False,
                          "error": f"External-source verification failed: {error}"},
               "summary": {"figures_checked": 0, "counts": {s: 0 for s in statuses},
                           "supplementary_verified": 0, "metrics_without_external_source": []}}
    for row in doc.get("results") or []:
        prim = row.get("primary_source") or {}
        _display_fields(row)
        row["primary_pdf_url"] = pdf_url(prim.get("document_reference"), prim.get("page"))
        row["primary_pdf_file"] = (prim.get("document_reference") or "").rsplit("/", 1)[-1] or None
        for comp in row.get("comparisons") or []:
            _display_fields(comp)
    return doc


def _file_signature(paths: dict[str, Path]) -> tuple:
    return tuple(
        (name, path.stat().st_mtime_ns if path.exists() else None)
        for name, path in sorted(paths.items())
    )


def load_bundle(company: str | None = None, period: str | None = None) -> dict[str, Any]:
    """Load the UI bundle for one company-year (default: SYS FY2025 reference).

    The cache key includes the ticker, the period and every input file's mtime, so a
    regenerated report is never served stale and two companies never share an entry.
    """
    ticker, period_u = normalise_request(company, period)
    if not is_legacy(ticker, period_u):
        entry = registry_entry(ticker, period_u)
        if entry is None:
            raise BundleRequestError(f"{ticker} {period_u} is not in the eligibility registry")
        if not entry.get("eligible"):
            raise BundleRequestError(
                f"{ticker} {period_u} is unsupported (Tier {entry.get('tier')}): "
                + "; ".join(entry.get("reasons") or [])
            )
    if not available(ticker, period_u):
        raise BundleNotGenerated(
            f"Report for {ticker} {period_u} has not been generated yet "
            f"(missing: {', '.join(missing_files(ticker, period_u))})"
        )
    paths = bundle_paths(ticker, period_u)
    signature = _file_signature(paths) + _file_signature(_independent_source_paths(ticker))
    bundle = _load_bundle_cached(ticker, period_u, signature)
    return copy.deepcopy(bundle)


def _assert_entity(ticker: str, period: str, docs: dict[str, dict[str, Any]]) -> None:
    for name, doc in docs.items():
        entity = (doc or {}).get("entity")
        if entity is not None and str(entity).upper() != ticker:
            raise BundleMismatch(f"{name} belongs to {entity}, not {ticker} ({period})")
    metrics = docs.get("metrics") or {}
    current = metrics.get("current_period")
    if current is not None and current != period:
        raise BundleMismatch(f"metrics are for {current}, not {period} ({ticker})")
    if current is None and period not in (metrics.get("metrics_by_period") or {}):
        raise BundleMismatch(f"metrics have no {period} block ({ticker})")


def _provenance(field: dict[str, Any]) -> str:
    """reported | derived | missing | inconsistent.

    A field is derived when the loader says so, or when the curated file records how it was
    computed (``derivation`` / ``components``, e.g. SYS TotalLiabilities = non-current +
    current liabilities). Without this, a computed figure would be counted as reported.
    """
    explicit = field.get("provenance")
    if explicit in {"missing", "inconsistent", "derived"}:
        return explicit
    if field.get("value") is None:
        return "missing"
    if field.get("derived") or field.get("derivation") or field.get("components"):
        return "derived"
    return "reported"


def _derivation_text(field: dict[str, Any]) -> str | None:
    if field.get("formula"):
        return field["formula"]
    components = field.get("components")
    if components:
        return " + ".join(components)
    return field.get("derivation")


EVIDENCE_GRADE_TEXT = {
    "strong": "Strong: figure, line-item label, statement title and year found together on the "
              "cited page (label and figure on the same extracted line)",
    "moderate": "Moderate: figure and line-item label found on the cited page, but PDF text "
                "extraction split them across lines",
    "weak": "Weak: only the digits were found on the cited page",
    "none": "None: the figure was not found on the cited page",
    "manually_curated": "Manually curated page reference (SYS reference dataset): not "
                        "machine-audited by audit_pdf_evidence.py",
    "not_applicable": "Derived figure: no single page; see its formula and inputs",
    "unchecked": "No automated source check recorded for this figure",
}


def _evidence_grade(field: dict[str, Any], obs: dict[str, Any], provenance: str,
                    legacy: bool) -> tuple[str, bool | None]:
    """(grade, unit_confirmed). unit_confirmed is None when the page declares no detectable unit."""
    if provenance == "derived":
        return "not_applicable", None
    if provenance != "reported":
        return "unchecked", None
    if legacy:
        return "manually_curated", None
    grade = (obs.get("source_check") or {}).get("grade") or "unchecked"
    declared, used = obs.get("declared_unit"), obs.get("stage_b_unit")
    if declared and used in {"thousand", "million"}:
        unit_confirmed: bool | None = declared == used
    else:
        unit_confirmed = None
    return grade, unit_confirmed


def _data_quality_rows(cleaned: dict, entry: dict | None) -> list[dict[str, Any]]:
    legacy = bool((entry or {}).get("legacy_reference"))
    observations = {
        obs.get("observation_id"): obs
        for obs in (entry or {}).get("evidence_observations") or []
    }
    text_match = {oid: obs.get("text_match") for oid, obs in observations.items()}
    rows = []
    periods = cleaned.get("periods") or {}
    for period in sorted(periods, reverse=True):
        fields = (periods[period] or {}).get("fields") or {}
        for metric in list(REQUIRED_FIELD_NAMES) + [m for m in fields if m not in REQUIRED_FIELD_NAMES]:
            field = fields.get(metric)
            if field is None:
                continue
            value = field.get("value")
            provenance = _provenance(field)
            obs = observations.get(field.get("observation_id")) or {}
            grade, unit_confirmed = _evidence_grade(field, obs, provenance, legacy)
            if unit_confirmed is True:
                unit_status = "confirmed"
            elif unit_confirmed is False:
                unit_status = "conflict"
            elif grade in {"strong", "moderate", "weak"} and obs.get("stage_b_unit") == "absolute":
                # The detector only recognises thousand/million scale declarations.
                unit_status = "absolute_no_scale_declared"
            elif grade in {"strong", "moderate", "weak"}:
                unit_status = "not_detected"
            else:
                unit_status = None
            rows.append({
                "period": period,
                "metric": metric,
                "required": metric in REQUIRED_FIELD_NAMES,
                "value_display": fmt_cleaned_value(value, field.get("unit") or "PKR"),
                "provenance": provenance,
                "reason": field.get("missing_reason")
                or (_derivation_text(field) if provenance == "derived" else None),
                "evidence_id": field.get("evidence_id"),
                "observation_id": field.get("observation_id"),
                "source": field.get("source"),
                "pdf_page": field.get("pdf_page"),
                "pdf_url": pdf_url(field.get("pdf_path"), field.get("pdf_page")),
                "label_in_source": field.get("label_in_source"),
                "original_value_text": field.get("original_value_text"),
                "original_unit": field.get("original_unit"),
                "text_match": text_match.get(field.get("observation_id")),
                "source_check": obs.get("source_check"),
                "declared_unit": obs.get("declared_unit"),
                "stage_b_unit": obs.get("stage_b_unit"),
                "evidence_grade": grade,
                "evidence_grade_text": EVIDENCE_GRADE_TEXT.get(grade, grade),
                "unit_confirmed": unit_confirmed,
                "unit_status": unit_status,
                "validation_status": field.get("validation_status"),
            })
    return rows


def _coverage(cleaned: dict, current: str, prior: str | None) -> dict[str, Any]:
    periods = cleaned.get("periods") or {}
    expected = [p for p in (current, prior) if p] if prior else [current]
    slots = len(REQUIRED_FIELD_NAMES) * 2  # a full report covers two periods
    counts = {"reported": 0, "derived": 0, "missing": 0, "inconsistent": 0}
    for period in expected:
        fields = (periods.get(period) or {}).get("fields") or {}
        for metric in REQUIRED_FIELD_NAMES:
            field = fields.get(metric) or {}
            prov = _provenance(field)
            counts[prov] = counts.get(prov, 0) + 1
    # Gaps inside the periods that exist (before counting an absent comparative year).
    counts["gaps_in_reported_periods"] = counts["missing"] + counts["inconsistent"]
    if not prior:
        counts["missing"] += len(REQUIRED_FIELD_NAMES)  # the absent comparative period
    available_slots = counts["reported"] + counts["derived"]
    return {
        **counts,
        "slots": slots,
        "available": available_slots,
        "coverage_pct": round(100.0 * available_slots / slots, 1),
        # Shown separately so derived figures are visible, not hidden inside "available".
        "direct_coverage_pct": round(100.0 * counts["reported"] / slots, 1),
        "derived_coverage_pct": round(100.0 * counts["derived"] / slots, 1),
    }


# Mismatch reasons that are explained, so they are listed but never lower trust.
_EXPLAINED_MISMATCH = {
    "restated": "explained by a restatement",
    "definition_may_differ": "the provider's line item is defined differently (see the note)",
    "providers_disagree": "independent providers disagree with each other, one confirms the figure",
}


def _external_effect(external: dict[str, Any] | None) -> dict[str, Any]:
    """How the independent-source layer changes trust (documented in the trust methodology).

    One aggregated status per report figure across all providers, so two providers never
    count the same figure twice. Only unexplained Mismatches lower the score.
    """
    rows = [r for r in (external or {}).get("results") or [] if r.get("scope") == "report"]

    def count(status: str) -> int:
        return sum(1 for r in rows if r.get("status") == status)

    def ref(r: dict[str, Any]) -> dict[str, Any]:
        return {"metric": r.get("metric"), "fiscal_year": r.get("fiscal_year"),
                "basis": r.get("basis"), "status": r.get("status"),
                "reason_code": r.get("reason_code"),
                "independent_evidence_id": r.get("independent_evidence_id"),
                "original_evidence_id": r.get("original_evidence_id")}

    penalised_rows = [r for r in rows if r.get("status") == "Mismatch"
                      and r.get("reason_code") not in _EXPLAINED_MISMATCH]
    explained_rows = [r for r in rows if r.get("status") == "Mismatch"
                      and r.get("reason_code") in _EXPLAINED_MISMATCH]
    compared = count("Verified") + count("Mismatch") + count("Restated")
    penalised = len(penalised_rows)
    factor = 1.0 - 0.5 * penalised / compared if compared else 1.0
    providers = [p.get("name") for p in (external or {}).get("providers") or [] if p.get("available")]
    return {
        "source_available": bool(((external or {}).get("source") or {}).get("available")),
        "providers": providers,
        "figures": len(rows),
        "compared": compared,
        "verified": count("Verified"),
        "mismatched": count("Mismatch"),
        "mismatched_unexplained": penalised,
        "restated": count("Restated"),
        "basis_mismatch": count("Basis Mismatch"),
        "period_mismatch": count("Period Mismatch"),
        "insufficient": count("Insufficient Evidence"),
        "unavailable": count("Unavailable"),
        "factor": round(factor, 4),
        "affecting_score": [ref(r) for r in penalised_rows],
        "explained_mismatches": [dict(ref(r), why=_EXPLAINED_MISMATCH[r.get("reason_code")])
                                 for r in explained_rows],
        "verified_figures": [ref(r) for r in rows if r.get("status") == "Verified"],
        "not_penalised": [ref(r) for r in rows if r.get("status") in
                          ("Restated", "Basis Mismatch", "Period Mismatch",
                           "Insufficient Evidence", "Unavailable")],
    }


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _trust_headline(*, total: int, pdf: int, limited: int, contradicted: int, unverifiable: int,
                    effect: dict[str, Any], gaps: bool) -> str:
    """One sentence the verification records support; claims are never called 'figures'."""
    if not total:
        return "No numeric claims could be checked"
    if contradicted:
        text = (f"{contradicted} of {_plural(total, 'claim')} contradicted by the evidence; "
                f"{pdf} confirmed by re-reading the annual-report PDF")
        if limited:
            text += f"; {limited} supported only by the same extracted data"
    elif pdf == total:
        text = f"All {_plural(total, 'claim')} confirmed by re-reading the annual-report PDF"
    elif pdf == 0 and limited == total:
        text = (f"All {_plural(total, 'claim')} are supported only by the same extracted data; "
                "none was confirmed by re-reading the annual-report PDF")
    else:
        text = f"{pdf} of {_plural(total, 'claim')} confirmed by re-reading the annual-report PDF"
        if limited:
            text += f"; {limited} supported only by the same extracted data"
    if unverifiable:
        text += f"; {unverifiable} could not be confirmed"
    if effect["compared"]:
        text += (f". Independent sources: {effect['verified']} of {effect['compared']} comparable "
                 "report figure(s) agree")
        if effect["mismatched_unexplained"]:
            text += f", {effect['mismatched_unexplained']} disagree without an explanation"
    elif effect["figures"]:
        text += (". No report figure could be compared with an independent source (not covered, "
                 "or not on the same basis or period)")
    if gaps:
        text += ". Some checks could not be run or required figures are missing"
    return text


def _trust_calculation(total: int, pdf: int, limited: int, coverage: dict[str, Any],
                       coverage_fraction: float, effect: dict[str, Any], factor: float,
                       score: float | None) -> str:
    """The score's arithmetic, written out so a reader can recompute it."""
    if score is None:
        return "Not computed: no numeric claims."
    cov = (f"{coverage['available']}/{coverage['slots']}" if coverage.get("slots")
           else f"{coverage_fraction:.4f}")
    ext = (f"(1 - 0.5 x {effect['mismatched_unexplained']}/{effect['compared']})"
           if effect["compared"] else "1 (no independent comparison)")
    return (f"({pdf} x 1.0 + {limited} x 0.5) / {total} claims x {cov} required figures x "
            f"{ext} x 100 = {score}")


def _trust(summary: dict[str, Any], coverage: dict[str, Any], *, prior: str | None,
           independent_prior: bool, legacy: bool,
           results: list[dict[str, Any]] | None = None,
           external: dict[str, Any] | None = None) -> dict[str, Any]:
    """Independence-weighted, coverage-adjusted trust score.

    Per numeric claim, credit is 1.0 when the original PDF confirms it (independent_pdf),
    0.5 when only the same extracted data (Stage B / curated reference) agrees
    (limited_independence), and 0 when it is contradicted (by the PDF alone or using mixed
    evidence) or unverifiable. Mixed-evidence contradictions are counted separately from
    contradictions decided by the PDF alone.

        trust = (pdf_supported + 0.5 x limited_supported) / total_claims x evidence_coverage

    Evidence coverage is required figures available across both periods / 16, so skipped
    checks never raise trust. Rates are reported separately so nothing is hidden in one number.
    """
    results = results or []
    total = len(results) or int(summary.get("total_claims") or 0)
    status_counts = {s: sum(1 for r in results if r.get("status") == s)
                     for s in ("Supported", "Contradicted", "Unverifiable")}
    if not results:
        status_counts = {"Supported": int(summary.get("supported") or 0),
                         "Contradicted": int(summary.get("contradicted") or 0),
                         "Unverifiable": int(summary.get("unverifiable") or 0)}
    pdf_supported = sum(1 for r in results if r.get("independence") == "independent_pdf"
                        and r.get("status") == "Supported")
    pdf_contradicted = sum(1 for r in results if r.get("status") == "Contradicted"
                           and r.get("independence") == "independent_pdf"
                           and (r.get("pdf_verification") or {}).get("outcome") == "Contradicted")
    mixed_contradicted = sum(1 for r in results if r.get("status") == "Contradicted"
                             and r.get("independence") == "mixed_evidence")
    input_contradicted = sum(1 for r in results if r.get("status") == "Unverifiable"
                             and (r.get("pdf_verification") or {}).get("input_contradicted"))
    limited_supported = status_counts["Supported"] - pdf_supported
    pdf_checked = any(r.get("pdf_verification") for r in results)
    pct = (lambda n: round(100.0 * n / total, 1) if total else None)  # noqa: E731
    claim_support = pct(status_counts["Supported"])
    coverage_pct = coverage["coverage_pct"]
    # Exact fractions: the displayed coverage is rounded, the score must not inherit that rounding.
    coverage_fraction = (coverage["available"] / coverage["slots"]) if coverage.get("slots") else \
        coverage_pct / 100.0
    credit = pdf_supported + 0.5 * limited_supported
    weighted = credit / total if total else None
    before_external = (100.0 * weighted * coverage_fraction) if weighted is not None else None
    effect = _external_effect(external)
    factor_exact = (1.0 - 0.5 * effect["mismatched_unexplained"] / effect["compared"]
                    if effect["compared"] else 1.0)
    adjusted = round(before_external * factor_exact, 1) if before_external is not None else None

    not_performed = []
    if not pdf_checked:
        not_performed.append("Independent PDF re-read of claims (no PDF verification recorded for "
                             "this report; regenerate it to run one)")
    if not prior:
        not_performed.append("Temporal / year-over-year checks (no comparative period)")
        not_performed.append("Revenue growth verification (no comparative period)")
    if prior and not independent_prior:
        not_performed.append("Prior-year original-filing cross-check (no earlier filing in Stage B)")
    gaps = coverage.get("gaps_in_reported_periods", coverage["missing"] + coverage["inconsistent"])
    if gaps:
        not_performed.append(
            f"{gaps} required figure(s) missing or inconsistent in the reported period(s), "
            "so the ratios that use them were not computed or checked"
        )
    unresolved = [
        {"claim_id": r.get("claim_id"), "metric": r.get("metric"), "period": r.get("period"),
         "status": r.get("status"), "reason": r.get("reason")}
        for r in results if r.get("status") in {"Unverifiable", "Contradicted"}
    ]
    missing_figures = coverage["missing"] + coverage["inconsistent"]
    contradicted = status_counts["Contradicted"]
    unverifiable = status_counts["Unverifiable"]
    disagree = effect["mismatched_unexplained"]
    # The label only claims what the records show: "Fully supported" needs every claim confirmed
    # by the original PDF, every check run, every required figure present and no unexplained
    # disagreement with an independent publisher.
    if not total:
        label = "No numeric claims to check"
    elif contradicted:
        label = "Contradictions found"
    elif disagree:
        label = "Independent sources disagree on some figures"
    elif pdf_supported == 0 and limited_supported:
        label = "Supported by the same extracted data only (not confirmed by the PDF)"
    elif unresolved or not_performed or missing_figures or limited_supported:
        label = "Partially supported by available evidence"
    elif coverage["derived"]:
        label = "Fully supported by available evidence, with derived inputs"
    else:
        label = "Fully supported by available evidence"
    headline = _trust_headline(total=total, pdf=pdf_supported, limited=limited_supported,
                               contradicted=contradicted, unverifiable=unverifiable,
                               effect=effect, gaps=bool(not_performed or missing_figures))
    if not pdf_checked:
        independence = "No independent PDF check recorded: same-source (limited-independence) checks only"
    elif total and pdf_supported == total:
        independence = ("PDF re-read: every claim confirmed against the original annual-report PDF "
                        "(the primary source, not an independent one)")
    else:
        independence = (
            f"{pdf_supported}/{total} claim(s) confirmed by re-reading the original PDF (primary source)"
            + (f"; {pdf_contradicted} contradicted by the PDF" if pdf_contradicted else "")
            + (f"; {mixed_contradicted} contradicted using mixed evidence (PDF + Stage B)"
               if mixed_contradicted else "")
            + (f"; {input_contradicted} not confirmed because the PDF disproves an input"
               if input_contradicted else "")
            + (f"; {limited_supported} supported only by the same extracted data (limited independence)"
               if limited_supported else "")
        )
    source_names = ", ".join(effect["providers"]) or "SBP FSA, PSX Data Portal"
    if effect["compared"]:
        independence += (
            f". Independent sources ({source_names}): {effect['verified']}/{effect['figures']} report "
            "figure(s) verified"
            + (f", {effect['mismatched']} mismatched" if effect["mismatched"] else "")
            + (f" ({effect['mismatched_unexplained']} unexplained)"
               if effect["mismatched"] and effect["mismatched_unexplained"] != effect["mismatched"] else "")
            + (f", {effect['restated']} restated" if effect["restated"] else ""))
    elif external is not None:
        independence += f". Independent sources ({source_names}): no report figure could be compared"
    return {
        "claim_support_pct": claim_support,
        "independent_pdf_pct": pct(pdf_supported),
        "limited_independence_pct": pct(limited_supported),
        "unverifiable_pct": pct(status_counts["Unverifiable"]),
        "contradicted_pct": pct(contradicted),
        "pdf_contradicted_pct": pct(pdf_contradicted),
        "mixed_contradicted_pct": pct(mixed_contradicted),
        "evidence_coverage_pct": coverage_pct,
        "direct_evidence_coverage_pct": coverage.get("direct_coverage_pct"),
        "derived_coverage_pct": coverage.get("derived_coverage_pct"),
        "trust_score": adjusted,
        "trust_score_before_external": round(before_external, 1) if before_external is not None else None,
        "external_source": effect,
        "status_label": label,
        "headline": headline,
        # Every input of the score, so the displayed number can be recomputed from the records.
        "components": {
            "total_claims": total,
            "pdf_confirmed_claims": pdf_supported,
            "limited_independence_claims": limited_supported,
            "contradicted_claims": contradicted,
            "unverifiable_claims": unverifiable,
            "claim_credit": credit,
            "required_figure_slots": coverage.get("slots"),
            "available_figure_slots": coverage.get("available"),
            "evidence_coverage_fraction": round(coverage_fraction, 6),
            "independent_compared": effect["compared"],
            "independent_unexplained_mismatches": disagree,
            "independent_factor": round(factor_exact, 6),
        },
        "calculation": _trust_calculation(total, pdf_supported, limited_supported, coverage,
                                          coverage_fraction, effect, factor_exact, adjusted),
        # Three separate questions, never merged into one claim.
        "dimensions": {
            "evidence_coverage": {
                "pct": coverage_pct, "available": coverage.get("available"),
                "required": coverage.get("slots"), "derived": coverage["derived"],
                "missing_or_inconsistent": missing_figures},
            "primary_source": {
                "description": "Claims re-read in the issuer's own annual-report PDF (primary "
                               "source, not an independent publisher).",
                "checked": pdf_checked, "total_claims": total, "pdf_confirmed": pdf_supported,
                "same_source_only": limited_supported, "contradicted": contradicted,
                "pdf_contradicted": pdf_contradicted, "mixed_evidence_contradicted": mixed_contradicted,
                "unverifiable": unverifiable},
            "independent_source": {
                "description": "Report figures compared with separately published data (SBP FSA, "
                               "PSX Data Portal).",
                "providers": effect["providers"], "figures": effect["figures"],
                "compared": effect["compared"], "verified": effect["verified"],
                "mismatched": effect["mismatched"], "unexplained_mismatches": disagree,
                "not_comparable": effect["basis_mismatch"] + effect["period_mismatch"]
                + effect["insufficient"], "unavailable": effect["unavailable"]},
        },
        "independence_label": independence,
        "pdf_check_recorded": pdf_checked,
        # PDF re-read matches the issuer's own annual report — not an independent publisher.
        # Keep independently_verified_claims as a backward-compatible alias of pdf_confirmed_claims.
        "pdf_confirmed_claims": pdf_supported,
        "independently_verified_claims": pdf_supported,
        "pdf_contradicted_claims": pdf_contradicted,
        "mixed_contradicted_claims": mixed_contradicted,
        "input_contradicted_claims": input_contradicted,
        "limited_independence_claims": limited_supported,
        "same_source_caveat": (
            "Distinguish three checks: (1) PDF re-read confirms the claim against the issuer's "
            "own annual-report PDF (primary source, not an independent publisher); (2) limited-"
            "independence Stage B checks confirm the report copies the extracted figure, not "
            "that the data matches the annual report; "
            "(3) independent-publisher verification compares FinSight's figure with SBP and/or "
            "PSX. SBP and PSX still originate from issuer accounts, so publisher agreement is "
            "not a certification of the company's accounting. Standalone never confirms "
            "consolidated."
        ),
        "derived_inputs": coverage["derived"],
        "missing_or_withheld_figures": missing_figures,
        "unresolved_claims": unresolved,
        "checks_not_performed": not_performed,
        "methodology": (
            "Trust = (claims confirmed by the original PDF x 1.0 + claims supported only by the "
            "same extracted data x 0.5) / total numeric claims x evidence coverage (required "
            "figures available across both periods / 16). Contradicted claims (by the PDF alone "
            "or using mixed PDF + Stage B evidence) and unverifiable claims earn no credit; a "
            "claim whose input the PDF disproves is unverifiable even if Stage B agrees. Claim "
            "support, independent-PDF, limited, unverifiable, PDF-contradicted and "
            "mixed-evidence-contradicted rates are shown separately. "
            "Independent-publisher layer (SBP Financial Statements Analysis and the PSX Data "
            "Portal): each report figure gets one aggregated status across providers, so two "
            "providers never inflate the score for the same figure. Trust is then multiplied by "
            "1 - 0.5 x (unexplained Mismatch report figures / Verified + Mismatch + Restated). "
            "Verified means independent-publisher agreement on the same basis and period — not "
            "proof that the issuer's accounting is correct, and not the same as PDF re-read "
            "primary-source confirmation. Unexplained Mismatches lower the factor. Mismatches "
            "explained by a documented approximate definition difference or by providers "
            "disagreeing with each other, Restated figures, Basis Mismatch (including "
            "standalone vs consolidated), Period Mismatch, Insufficient Evidence (including "
            "metrics that are not directly comparable), and Unavailable leave the factor "
            "unchanged. Missing external data is never treated as poor reliability. "
            "The score is computed from exact counts (available / required figure slots, "
            "unexplained mismatches / compared) and rounded once; 'calculation' shows the "
            "arithmetic. The same rule applies to every company, period and generation mode "
            "(deterministic or LLM): only the verification records are used. The label says "
            "'Fully supported' only when every claim is confirmed by the original PDF, every "
            "check ran, every required figure is present and no independent source disagrees."
        ),
        "legacy_reference": legacy,
    }


# Ratio formulas used for calculation verification (independent re-computation).
_RATIO_FORMULAS = {
    "GrossProfitMargin": (("GrossProfit", "Revenue"), lambda a, b: a / b * 100.0),
    "NetProfitMargin": (("NetIncome", "Revenue"), lambda a, b: a / b * 100.0),
    "CurrentRatio": (("CurrentAssets", "CurrentLiabilities"), lambda a, b: a / b),
    "DebtToEquity": (("TotalLiabilities", "TotalEquity"), lambda a, b: a / b),
    "OperatingMargin": (("OperatingProfit", "Revenue"), lambda a, b: a / b * 100.0),
    "ReturnOnAssets": (("NetIncome", "TotalAssets"), lambda a, b: a / b * 100.0),
    "ReturnOnEquity": (("NetIncome", "TotalEquity"), lambda a, b: a / b * 100.0),
}


def _calculation_verification(cleaned: dict, metrics: dict, current: str,
                              prior: str | None) -> dict[str, Any]:
    """Recompute every ratio from the cleaned figures and compare with the stored metric.

    This is a separate implementation of the formulas, so it catches calculation errors in
    the metrics step. It says nothing about whether the input figures are right; that is
    source verification.
    """
    periods = cleaned.get("periods") or {}
    rows = []
    for period in [p for p in (current, prior) if p]:
        fields = (periods.get(period) or {}).get("fields") or {}
        stored = {**((metrics.get("metrics_by_period") or {}).get(period) or {}),
                  **((metrics.get("extended_metrics_by_period") or {}).get(period) or {})}
        for name, (inputs, fn) in _RATIO_FORMULAS.items():
            values = [(fields.get(i) or {}).get("value") for i in inputs]
            payload = stored.get(name) or {}
            stored_value = payload.get("value") if payload.get("available", True) else None
            if any(v is None for v in values) or not values[1]:
                status = "not_computable" if stored_value is None else "mismatch"
                recomputed = None
            else:
                recomputed = fn(float(values[0]), float(values[1]))
                if stored_value is None:
                    status = "missing_metric"
                else:
                    # Dual-basis periods may store the original-filing variant as primary.
                    variants = [stored_value] + [
                        v.get("value") for v in (payload.get("by_basis") or {}).values()
                        if v.get("value") is not None
                    ]
                    status = "match" if any(abs(recomputed - float(v)) <= 1e-6 * max(1.0, abs(recomputed))
                                            for v in variants) else "mismatch"
            rows.append({"period": period, "metric": name, "inputs": list(inputs),
                         "recomputed": recomputed, "stored": stored_value, "status": status})
        if period == current and prior:
            cur_rev = (fields.get("Revenue") or {}).get("value")
            prev_rev = ((periods.get(prior) or {}).get("fields") or {}).get("Revenue", {}).get("value")
            payload = ((metrics.get("metrics_by_period") or {}).get(period) or {}).get("RevenueGrowth") or {}
            stored_value = payload.get("value")
            if cur_rev is None or not prev_rev:
                status, recomputed = "not_computable", None
            else:
                recomputed = (float(cur_rev) - float(prev_rev)) / abs(float(prev_rev)) * 100.0
                variants = [stored_value] + [v.get("value") for v in (payload.get("by_basis") or {}).values()]
                status = "match" if any(v is not None and abs(recomputed - float(v)) <= 1e-6 * max(1.0, abs(recomputed))
                                        for v in variants) else "mismatch"
            rows.append({"period": period, "metric": "RevenueGrowth", "inputs": ["Revenue", "Revenue (prior)"],
                         "recomputed": recomputed, "stored": stored_value, "status": status})
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"rows": rows, "counts": counts}


def _source_verification(dq_rows: list[dict[str, Any]], legacy: bool) -> dict[str, Any]:
    """Per-figure check of the reported inputs against their cited PDF page."""
    reported = [r for r in dq_rows if r["provenance"] == "reported" and r["required"]]
    grades: dict[str, int] = {}
    unit_ok = unit_conflict = unit_unconfirmed = 0
    for r in reported:
        grade = r.get("evidence_grade") or "unchecked"
        grades[grade] = grades.get(grade, 0) + 1
        if r.get("unit_confirmed") is True:
            unit_ok += 1
        elif r.get("unit_confirmed") is False:
            unit_conflict += 1
        elif not legacy:
            unit_unconfirmed += 1
    return {
        "figures": len(reported),
        "grades": grades,
        "machine_audited": not legacy,
        "unit_declared_and_consistent": unit_ok,
        "unit_conflicts": unit_conflict,
        "unit_not_confirmed": unit_unconfirmed,
        "note": (
            "SYS FY2025 page references were curated manually for the reference dataset. They "
            "are not machine-audited by audit_pdf_evidence.py and carry no automated strong/"
            "moderate grade."
            if legacy else
            "strong = the figure appears as a whole number on the cited page, on the same line "
            "as its line-item label, on a page titled with the right statement and year; "
            "moderate = figure and label on the page but not on one extracted line (often a "
            "table-layout effect); weak = only the digits occur. 'Unit not confirmed' means the "
            "cited page has no detectable thousand/million declaration, so the unit could not be "
            "independently confirmed (it is not a conflict). Figures that contradict their page "
            "(unit conflict or value not present) are withheld before generation."
        ),
    }


_MODE_TEXT = {
    "independent_pdf": "Confirmed by PDF re-read (primary source): the figure(s) were re-read from the original "
                       "annual-report PDF page and compared with the claim; ratios were recomputed "
                       "from PDF-read inputs",
    "unverifiable": "Unverifiable: neither the original PDF nor the reference store could confirm "
                    "the claim (or the PDF disproves an input, so Stage B agreement does not count)",
    "mixed_evidence": "Contradicted using mixed evidence: a figure read from the original PDF "
                      "disproves a Stage B input, and the claim still fails when recomputed with "
                      "that PDF figure; another input could not be read from the PDF, so Stage B "
                      "supplied it. Not counted as independent PDF evidence",
    "independent": "checked against a figure from a different filing (the prior year's original "
                   "annual report): independent of the data used to write the report",
    "limited_independence": "checked against the reference store, but the reference figure comes "
                            "from the same annual report (same Stage B observation) the report was "
                            "written from: confirms the claim states the reported figure correctly, "
                            "not that the figure itself is right",
    "generation": "checked against the same evidence store the writer used (circular by "
                  "construction): confirms transcription and rounding only",
}


def _claim_verification(primary: list[dict[str, Any]], generation: list[dict[str, Any]],
                        independent_available: bool) -> dict[str, Any]:
    modes: dict[str, dict[str, int]] = {}
    source = primary if independent_available else generation
    for r in source:
        mode = r.get("verification_mode") or "generation"
        bucket = modes.setdefault(mode, {"claims": 0, "supported": 0})
        bucket["claims"] += 1
        bucket["supported"] += r.get("status") == "Supported"
    return {
        "modes": modes,
        "mode_descriptions": {m: _MODE_TEXT.get(m, m) for m in modes},
        "generation_closed_loop": {
            "claims": len(generation),
            "supported": sum(1 for r in generation if r.get("status") == "Supported"),
            "description": _MODE_TEXT["generation"],
        },
        "independent_share_pct": round(
            100.0 * (modes.get("independent_pdf") or {}).get("claims", 0) / len(source), 1
        ) if source else None,
    }


def _extended_rows(metrics: dict) -> list[dict[str, Any]]:
    rows = []
    for period, block in sorted((metrics.get("extended_metrics_by_period") or {}).items(), reverse=True):
        for name, payload in (block or {}).items():
            rows.append({
                "period": period,
                "metric": name,
                "value_display": fmt_claim_value(payload.get("rounded"), payload.get("unit") or ""),
                "available": payload.get("available", payload.get("value") is not None),
                "formula": payload.get("formula"),
                "inputs": payload.get("inputs") or [],
                "derived_inputs": payload.get("derived_inputs") or [],
                "reason": payload.get("unavailable_reason"),
            })
    return rows


def _figures(cleaned: dict, metrics: dict, periods: list[str]) -> dict[str, dict[str, Any]]:
    """Every figure the visual report may plot, per period, with provenance.

    Money is in billions of the reporting currency. Ratios come straight from the Python
    metrics. ``None`` means unavailable: the UI must say so, never plot it as zero.
    """
    out: dict[str, dict[str, Any]] = {}
    for period in periods:
        fields = ((cleaned.get("periods") or {}).get(period) or {}).get("fields") or {}
        block: dict[str, Any] = {}
        for name in ("Revenue", "NetIncome", "GrossProfit", "TotalEquity", "TotalLiabilities"):
            field = fields.get(name) or {}
            value = field.get("value")
            block[name] = {
                "v": float(value) / 1e9 if value is not None else None,
                "provenance": _provenance(field),
                "page": field.get("pdf_page"),
            }
        ratios = (metrics.get("metrics_by_period") or {}).get(period) or {}
        for name in ("RevenueGrowth", "GrossProfitMargin", "NetProfitMargin", "DebtToEquity", "CurrentRatio"):
            payload = ratios.get(name) or {}
            value = payload.get("value") if payload.get("available", True) else None
            block[name] = {"v": float(value) if value is not None else None,
                           "derived_inputs": payload.get("derived_inputs") or []}
        out[period] = block
    return out


@lru_cache(maxsize=16)
def _load_bundle_cached(ticker: str, period: str, _signature: tuple) -> dict[str, Any]:
    paths = bundle_paths(ticker, period)
    legacy = is_legacy(ticker, period)

    cleaned = json.loads(paths["cleaned"].read_text(encoding="utf-8"))
    metrics = json.loads(paths["metrics"].read_text(encoding="utf-8"))
    claims_doc = json.loads(paths["claims"].read_text(encoding="utf-8"))
    generation = json.loads(paths["verification"].read_text(encoding="utf-8"))
    independent = None
    independent_available = paths["independent_verification"].exists()
    if independent_available:
        independent = json.loads(paths["independent_verification"].read_text(encoding="utf-8"))
    reference = None
    if paths["reference"].exists():
        reference = json.loads(paths["reference"].read_text(encoding="utf-8"))
    _assert_entity(ticker, period, {
        "cleaned": cleaned, "metrics": metrics, "claims": claims_doc,
        "verification": generation, "independent_verification": independent or {},
        "reference": reference or {},
    })

    report_meta = (
        json.loads(paths["report_json"].read_text(encoding="utf-8"))
        if paths["report_json"].exists() else {}
    )
    report_text = paths["report_txt"].read_text(encoding="utf-8")
    manifest = (
        json.loads(paths["manifest"].read_text(encoding="utf-8"))
        if paths["manifest"].exists() and not legacy else {}
    )

    primary_results = (independent or generation).get("results") or []
    generation_results = generation.get("results") or []
    evidence_status = status_by_evidence(primary_results)
    status_by_claim = {row.get("claim_id"): row for row in primary_results}

    claims = claims_doc.get("claims") or []
    claim_rows = []
    for claim in claims:
        cid = claim.get("claim_id")
        status_row = status_by_claim.get(cid) or {}
        claim_rows.append(
            {
                "claim_id": cid,
                "metric": claim.get("metric"),
                "claimed_display": fmt_claim_value(
                    claim.get("claimed_value"), claim.get("unit") or ""
                ),
                "period": claim.get("period"),
                "value_basis": claim.get("value_basis") or "—",
                "source_filing": claim.get("source_filing") or "—",
                "comparison_period": claim.get("comparison_period") or "—",
                "evidence_id": claim.get("evidence_id"),
                "status": status_row.get("status", "—"),
                "verification_mode": status_row.get("verification_mode") or "—",
                "independence_label": _pdf_fields(status_row)["independence_label"]
                if status_row else "—",
            }
        )

    snapshot: dict[str, dict] = {}
    for row in primary_results:
        key = row.get("metric_key") or row.get("metric")
        snapshot.setdefault(key, {})[row.get("period")] = {
            "v": row.get("verified_value"),
            "status": row.get("status"),
            "id": (row.get("evidence_ids") or [None])[0],
            "page": row.get("pdf_page"),
            "src": row.get("source"),
            "basis": row.get("value_basis"),
        }

    independent_summary = _summary_from_verification(independent)
    generation_summary = _summary_from_verification(generation)
    # Dashboard KPIs: independent primary when available
    summary = independent_summary if independent_available else generation_summary

    current = metrics.get("current_period") or period
    prior = metrics.get("prior_period") if "prior_period" in metrics else "FY2024"
    entry = registry_entry(ticker, period)
    coverage = _coverage(cleaned, current, prior)
    independent_prior = bool(
        ((reference or {}).get("independence_summary") or {}).get("fields_from_ar2024_original")
    )
    external = _external_verification(ticker, period, cleaned)
    trust = _trust(summary, coverage, prior=prior, independent_prior=independent_prior,
                   legacy=legacy, results=primary_results, external=external)
    dq_rows = _data_quality_rows(cleaned, entry)
    company_listing = next((c for c in load_registry().get("companies") or []
                            if c.get("ticker") == ticker), {})
    verification_levels = {
        "source": _source_verification(dq_rows, legacy),
        "calculation": _calculation_verification(cleaned, metrics, current, prior),
        "claims": _claim_verification(primary_results, generation_results, independent_available),
    }
    evidence_info = (entry or {}).get("evidence") or {}
    if legacy:
        data_source = "Curated SYS reference dataset (AR2025 + AR2024 originals)"
    else:
        data_source = "Stage B corrected observations (Phase 15) + annual-report PDFs"
    current_block = (cleaned.get("periods") or {}).get(current) or {}

    rel = lambda p: str(p.relative_to(ROOT)).replace("\\", "/")  # noqa: E731
    return {
        "available": True,
        "request": {"company": ticker, "period": period},
        "snapshot": snapshot,
        "company": {
            "ticker": metrics.get("entity") or ticker,
            "name": metrics.get("name") or cleaned.get("name") or ticker,
            "currency": metrics.get("currency") or cleaned.get("currency") or "PKR",
            "basis": metrics.get("basis") or cleaned.get("basis") or "consolidated",
            "period_kind": metrics.get("period_kind") or "annual",
            "comparison": metrics.get("comparison") or f"{current} vs {prior}",
            "period": current,
            "prior_period": prior,
            "period_end": current_block.get("period_end"),
            "sector": cleaned.get("sector") or (entry or {}).get("sector"),
            "data_source": data_source,
            "tier": (entry or {}).get("tier", 2 if legacy else None),
            "completeness": (entry or {}).get("completeness"),
            "history": (entry or {}).get("history"),
            "periods_in_report": (entry or {}).get("periods_in_report"),
            "eligible_report_years": company_listing.get("eligible_report_years"),
            "legacy_reference": legacy,
        },
        "header": {
            "verification_status": _status_line(summary, verification_levels["claims"],
                                                independent_available),
            "temporal_verification": (entry or {}).get("temporal_verification"),
            "evidence_coverage": coverage,
            "derived_fields": [f"{r['period']} {r['metric']}" for r in dq_rows if r["provenance"] == "derived"],
            "missing_fields": [f"{r['period']} {r['metric']}" for r in dq_rows
                               if r["required"] and r["provenance"] == "missing"],
            "inconsistent_fields": [f"{r['period']} {r['metric']}" for r in dq_rows
                                    if r["provenance"] == "inconsistent"],
            "temporal_checks": bool(prior),
            "independent_prior_filing": independent_prior,
            "pdf_text_match_rate": evidence_info.get("text_match_rate"),
            "pdf_text_checked": evidence_info.get("text_checked"),
            "evidence_available": evidence_info.get("pdf_available"),
        },
        "trust": trust,
        "verification_levels": verification_levels,
        "figures": _figures(cleaned, metrics, [p for p in (prior, current) if p]),
        "data_quality": dq_rows,
        "extended_metrics": _extended_rows(metrics),
        "metrics_unavailable": metrics.get("metrics_unavailable") or [],
        "manifest": {
            "generated_at": manifest.get("generated_at"),
            "stage_b_sha256": manifest.get("stage_b_sha256"),
            "observation_count": len(manifest.get("observation_ids") or []),
        } if manifest else None,
        "headline": metrics.get("headline_fy2025") or {},
        "dual_basis_fy2024": _dual_basis_summary(metrics),
        "summary": summary,
        "independent_summary": independent_summary,
        "generation_summary": generation_summary,
        "independent_verification_available": independent_available,
        "pdf_verification": (independent or {}).get("pdf_verification"),
        "external_verification": external,
        "report": {
            "text": report_text,
            "html": highlight_report(report_text, evidence_status),
            "generation_mode": report_meta.get("generation_mode", "template"),
            "generation_mode_label": _generation_mode_label(report_meta),
            "mode_note": report_meta.get("mode_note"),
            "llm_used": _llm_used(report_meta),
            "filename": paths["report_txt"].name,
            "generated_at": report_meta.get("generated_at"),
        },
        "claims": claim_rows,
        "verification": _verify_rows(primary_results),
        "independent_verification": _verify_rows(primary_results)
        if independent_available
        else [],
        "generation_verification": _verify_rows(generation_results),
        "unresolved": unresolved_rows(primary_results),
        "restatement_diffs": restatement_diff_rows(reference),
        "reference_meta": {
            "generated_at": (reference or {}).get("generated_at"),
            "role": (reference or {}).get("role"),
            "independence_summary": (reference or {}).get("independence_summary"),
        },
        "evidence": build_evidence_rows(cleaned, metrics),
        "paths": {name: rel(path) for name, path in paths.items() if path.exists()},
    }


def _llm_used(report_meta: dict[str, Any]) -> bool:
    mode = str(report_meta.get("generation_mode") or "")
    return "llm" in mode.lower() and "deterministic" not in mode.lower()


def _generation_mode_label(report_meta: dict[str, Any]) -> str:
    """Plain disclosure of how the report text was written (never implies an LLM when none ran)."""
    if _llm_used(report_meta):
        return "AI Writer (Groq)"
    note = str(report_meta.get("mode_note") or "")
    if "failure" in note.lower() or "failed" in note.lower():
        return "Template Writer (Offline, Groq fallback)"
    if report_meta.get("llm_available") is False or "unavailable" in note.lower():
        return "Template Writer (Offline)"
    return "Template Writer (Offline)"


def _status_line(summary: dict[str, Any], claims_level: dict[str, Any],
                 independent_available: bool) -> str:
    """Header text that never calls a check independent when it is not."""
    text = f"{summary.get('supported', 0)}/{summary.get('total_claims', 0)} claims supported"
    if summary.get("contradicted"):
        text += f", {summary['contradicted']} contradicted"
    if summary.get("unverifiable"):
        text += f", {summary['unverifiable']} unverifiable"
    if not independent_available:
        return text + " (generation closed loop only: circular, not independent)"
    modes = claims_level.get("modes") or {}
    parts = []
    if modes.get("independent_pdf"):
        parts.append(f"{modes['independent_pdf']['claims']} checked against the original annual-report "
                     "PDF (independent)")
    if modes.get("mixed_evidence"):
        parts.append(f"{modes['mixed_evidence']['claims']} contradicted using mixed evidence "
                     "(PDF + Stage B, not independent)")
    if modes.get("unverifiable"):
        parts.append(f"{modes['unverifiable']['claims']} not confirmable from the PDF or reference store")
    if modes.get("independent"):
        parts.append(f"{modes['independent']['claims']} cross-checked against a prior-year "
                     "original filing (same issuer)")
    if modes.get("limited_independence"):
        parts.append(f"{modes['limited_independence']['claims']} checked against cited evidence "
                     "(limited independence: same filing as the report data)")
    return text + (" — " + "; ".join(parts) if parts else "")


def apply_verification(bundle: dict[str, Any], claims_doc: dict[str, Any],
                       verification: dict[str, Any], report_text: str) -> dict[str, Any]:
    """Return a copy of ``bundle`` re-scored with a new verification document (demo errors)."""
    out = copy.deepcopy(bundle)
    results = verification.get("results") or []
    status_by_claim = {row.get("claim_id"): row for row in results}
    out["claims"] = [
        {
            **row,
            "status": (status_by_claim.get(row["claim_id"]) or {}).get("status", row.get("status")),
        }
        for row in out.get("claims") or []
    ]
    for claim in claims_doc.get("claims") or []:
        for row in out["claims"]:
            if row["claim_id"] == claim.get("claim_id"):
                row["claimed_display"] = fmt_claim_value(claim.get("claimed_value"), claim.get("unit") or "")
                row["period"] = claim.get("period")
    out["verification"] = _verify_rows(results)
    out["independent_verification"] = []
    out["unresolved"] = unresolved_rows(results)
    out["summary"] = _summary_from_verification(verification)
    out["independent_verification_available"] = False
    out["report"]["text"] = report_text
    out["report"]["html"] = highlight_report(report_text, status_by_evidence(results))
    snapshot: dict[str, dict] = {}
    for row in results:
        key = row.get("metric_key") or row.get("metric")
        snapshot.setdefault(key, {})[row.get("period")] = {
            "v": row.get("verified_value"), "status": row.get("status"),
            "id": (row.get("evidence_ids") or [None])[0], "page": row.get("pdf_page"),
            "src": row.get("source"), "basis": row.get("value_basis"),
        }
    out["snapshot"] = snapshot
    coverage = out["header"]["evidence_coverage"]
    out["trust"] = _trust(out["summary"], coverage, prior=out["company"].get("prior_period"),
                          independent_prior=out["header"].get("independent_prior_filing", False),
                          legacy=out["company"].get("legacy_reference", False),
                          results=results, external=out.get("external_verification"))
    pdf_live = any(r.get("pdf_verification") for r in results)
    out["verification_levels"]["claims"] = _claim_verification(results, results, pdf_live)
    out["header"]["verification_status"] = _status_line(
        out["summary"], out["verification_levels"]["claims"], pdf_live)
    out["pdf_verification"] = verification.get("pdf_verification") or None
    return out


def read_evidence_pdf(path_arg: str) -> tuple[str | None, bytes | None]:
    """Resolve an evidence-PDF request: (normalised relpath or None, bytes or None).

    Only paths of the form ``data/raw/*.pdf`` that the registry cites are served. Bytes come
    from data/raw on disk, or are read in memory from data.zip; the archive is never extracted.
    """
    ingestion = str(FFI / "data_ingestion")
    if ingestion not in sys.path:
        sys.path.insert(0, ingestion)
    import pdf_evidence  # noqa: WPS433 - FFI module, path added above

    requested = (path_arg or "").replace("\\", "/").lstrip("/")
    if requested in curated_pdf_paths():
        path = DATA.parent / requested
        return requested, path.read_bytes() if path.is_file() else None
    relpath = pdf_evidence.normalise_relpath(path_arg or "")
    if relpath is None or relpath not in pdf_allowlist():
        return relpath, None
    return relpath, pdf_evidence.read_pdf_bytes(relpath)


def _generated_reports() -> list[tuple[str, str, dict[str, Any]]]:
    """(ticker, period, cleaned) for every generated company-year report on disk."""
    out: list[tuple[str, str, dict[str, Any]]] = []
    for company in eligible_companies()["companies"]:
        ticker = company["ticker"]
        for year in company.get("years") or []:
            period = year["period"]
            if not available(ticker, period):
                continue
            cleaned_path = bundle_paths(ticker, period)["cleaned"]
            try:
                cleaned = json.loads(cleaned_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            out.append((ticker, period, cleaned))
    return out


@lru_cache(maxsize=4)
def _independent_coverage_cached(signature: tuple) -> dict[str, Any]:
    del signature  # used only as the cache key
    ms = _multi_source_module()
    ingestion = str(FFI / "data_ingestion")
    if ingestion not in sys.path:
        sys.path.insert(0, ingestion)
    import stage_b_loader  # noqa: WPS433

    try:
        rows = stage_b_loader.load_rows()
    except FileNotFoundError:
        rows = ()
    reports = _generated_reports()
    tickers = sorted({t for t, _, _ in reports} |
                     {c["ticker"] for c in eligible_companies()["companies"]})
    return ms.coverage_across_reports(reports, stage_b_rows=rows, tickers=tickers)


def independent_source_coverage(*, refresh: bool = False) -> dict[str, Any]:
    """Cross-company coverage of the independent-source layer (stored snapshots only).

    Counts report figures only; Unavailable means no comparable independent value, never zero.
    Cached on the mtimes of every cleaned JSON and every independent-source snapshot.
    """
    if refresh:
        _independent_coverage_cached.cache_clear()
    paths: dict[str, Path] = {}
    for ticker, period, _ in _generated_reports():
        paths[f"cleaned:{ticker}:{period}"] = bundle_paths(ticker, period)["cleaned"]
        paths.update({f"{ticker}:{k}": v for k, v in _independent_source_paths(ticker).items()})
    try:
        paths["sbp_map"] = _multi_source_module().sbp.MAP_PATH
    except Exception:  # noqa: BLE001
        pass
    return copy.deepcopy(_independent_coverage_cached(_file_signature(paths)))
