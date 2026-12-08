"""Multi-source independent verification engine (providers, provenance, basis, coverage).

Builds on ``external_sources`` (PSX Data Portal) and ``sbp_fsa`` (State Bank of Pakistan) and
compares every annual-report figure FinSight holds for a report (Stage B observations of the
report's own filing, both bases) with every provider that covers it. Principles:

* **One record format.** Each provider value becomes an ``IndependentRecord`` with its
  provider, ticker, metric, period end, basis, currency, unit scale, the value as published
  and in rupees, and its exact location (URL + table cell / sheet cell) and content hash.
* **Stated vs unconfirmed metadata.** Basis, currency and period alignment are *stated* only
  when the provider publishes them (SBP: "Un-consolidated accounts", "Amount in Rs. '000",
  fiscal-year definition + year-end month). The PSX portal states its unit but not its basis
  or currency, and its year labels are not period ends: for a company-year those are
  *established* only when its figure agrees with SBP (stated basis and currency) and SBP in
  turn agrees with the annual report on that basis. Otherwise PSX results are
  Insufficient Evidence - never Verified on inferred metadata.
* **Never compare different bases as equivalent.** A consolidated figure is only compared
  with a consolidated source value. A provider value that equals the *other* basis' figure is
  a Basis Mismatch (its stated basis is contradicted), not a verification.
* **Restatements are evidenced, not assumed.** Restated needs a second version of the same
  figure - the annual report's comparative vs original filing (Stage B) or another edition
  of the same provider - that the source agrees with.
* **One status per figure across providers** for trust, so two providers never double count;
  each provider's comparison stays visible underneath.
* **Ratios** are "independently verified" only when every input is independently verified.
* **Republication check.** Two providers that agree with each other everywhere *including*
  where both differ from the annual report would be one underlying source; such a pair is
  flagged and the lower-class provider does not count as separate corroboration.

No network access: only stored snapshots are read. Original values are never changed.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

FFI_ROOT = Path(__file__).resolve().parents[1]
for _extra in (FFI_ROOT / "initial_verification", FFI_ROOT / "data_ingestion"):
    if str(_extra) not in sys.path:
        sys.path.insert(0, str(_extra))

import external_sources as psx  # noqa: E402
import sbp_fsa as sbp  # noqa: E402

METHOD = "multi_source_v2"

VERIFIED = "Verified"
MISMATCH = "Mismatch"
UNAVAILABLE = "Unavailable"
INSUFFICIENT = "Insufficient Evidence"
PERIOD_MISMATCH = "Period Mismatch"
BASIS_MISMATCH = "Basis Mismatch"
RESTATED = "Restated"
STATUSES = (VERIFIED, MISMATCH, UNAVAILABLE, INSUFFICIENT, PERIOD_MISMATCH, BASIS_MISMATCH, RESTATED)

INDEPENDENCE_CLASSES = {
    "independently_published": "Independently published source",
    "third_party_republished": "Third-party republished source",
    "company_provided": "Company-provided source",
    "original_annual_report": "Original annual report",
    "derived": "Derived or calculated value",
}

PROVIDERS: dict[str, dict[str, Any]] = {
    "sbp_fsa": {
        "provider_id": "sbp_fsa",
        "name": sbp.PROVIDER_NAME,
        "publisher": sbp.PUBLISHER,
        "website": sbp.LANDING_URL,
        "independence_class": "independently_published",
        "compiled_by": "SBP Statistics and Data Services Department",
        "originates_from": "companies' published un-consolidated annual accounts",
        "acquisition": "official .xlsx download (no API); per-company rows stored with cell references",
        "update_frequency": "annual edition (FY20-FY25 published Feb 2026; FY19-FY24 Oct 2025)",
        "access": "public, no key",
        "basis_policy": "stated: un-consolidated",
        "currency_policy": "stated: Rs. '000",
        "period_policy": "stated: FYyy = year-ends Jul yy-1 to Jun yy, with each company's year-end month",
        "rank": 1,
    },
    "psx_dps": {
        "provider_id": "psx_dps",
        "name": psx.SOURCE_NAME,
        "publisher": psx.SOURCE_PUBLISHER,
        "website": "https://dps.psx.com.pk/",
        "independence_class": "third_party_republished",
        "compiled_by": "Capital Stake (data vendor), republished on the PSX Data Portal",
        "originates_from": "issuer filings, standardized by Capital Stake (basis not stated)",
        "acquisition": "public company web page (Financials section), stored snapshots",
        "update_frequency": "rolling: latest 4 annual years",
        "access": "public web page, no API key (Capital Stake's REST API needs a paid key: HTTP 403)",
        "basis_policy": "not stated - established per company-year only through SBP agreement",
        "currency_policy": "not stated (unit 'thousands' is stated) - established through SBP agreement",
        "period_policy": "year labels only - aligned to period ends through SBP agreement",
        "rank": 2,
    },
}

# Comparability between FinSight Stage B / annual-report labels and each provider's line item.
# aligned: same economic meaning for verification purposes.
# approximate: usually comparable; residual definition risk is disclosed on mismatch.
# not_directly_comparable: names overlap but definitions differ enough that agreement is not
#   treated as verification and disagreement is Insufficient Evidence, not Mismatch.
COMPARABILITY_ALIGNED = "aligned"
COMPARABILITY_APPROXIMATE = "approximate"
COMPARABILITY_NOT_DIRECT = "not_directly_comparable"

# canonical metric -> how each source reports it + definition / comparability metadata
METRICS: dict[str, dict[str, Any]] = {
    "Revenue": {
        "statement": "income", "stage_b": "revenue", "sbp": r"^1\. Sales$", "psx": "Sales",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Annual-report revenue / net sales for the reporting basis",
            "sbp_fsa": "1. Sales (un-consolidated)",
            "psx_dps": "Sales (Capital Stake standardised annual column)",
        },
    },
    "CostOfRevenue": {
        "statement": "income", "stage_b": "cost_of_sales", "sbp": r"^2\. Cost of sales$",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Cost of sales / cost of revenue",
            "sbp_fsa": "2. Cost of sales",
            "psx_dps": None,
        },
    },
    "GrossProfit": {
        "statement": "income", "stage_b": "gross_profit", "sbp": r"^3\. Gross profit",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Gross profit",
            "sbp_fsa": "3. Gross profit / (loss) (Sales - Cost of sales)",
            "psx_dps": None,
        },
    },
    "OperatingProfit": {
        "statement": "income", "stage_b": "operating_profit", "sbp": r"^6\. EBIT\b",
        "comparability": COMPARABILITY_NOT_DIRECT,
        "definition_note": "SBP reports EBIT (gross profit - expenses + other income); "
                           "annual reports may define operating profit differently",
        "definitions": {
            "finsight": "Operating profit as labelled in the annual report",
            "sbp_fsa": "6. EBIT (gross profit - operating expenses + other income)",
            "psx_dps": None,
        },
    },
    "ProfitBeforeTax": {
        "statement": "income", "stage_b": "profit_before_tax",
        "sbp": r"^\d+\. Profit / \(loss\) before taxation\b",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Profit before taxation",
            "sbp_fsa": "Profit / (loss) before taxation",
            "psx_dps": None,
        },
    },
    "NetIncome": {
        "statement": "income", "stage_b": "profit_after_tax",
        "sbp": r"^\d+\. Profit / \(loss\) after tax\b", "psx": "Profit after Taxation",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Profit after tax / net income",
            "sbp_fsa": "Profit / (loss) after tax",
            "psx_dps": "Profit after Taxation",
        },
    },
    "EPS": {
        "statement": "income", "stage_b": None, "psx": "EPS", "unit": "PKR per share",
        "comparability": COMPARABILITY_APPROXIMATE,
        "definitions": {
            "finsight": None,
            "sbp_fsa": None,
            "psx_dps": "EPS (not scaled; basis not stated)",
        },
    },
    "TotalAssets": {
        "statement": "balance", "stage_b": "total_assets", "sbp": r"^Total Assets \(A\+B\)",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Total assets",
            "sbp_fsa": "Total Assets (A+B)",
            "psx_dps": None,
        },
    },
    "TotalLiabilities": {
        "statement": "balance", "stage_b": "total_liabilities",
        "sbp_sum": [r"^D\. Non-Current Liabilities", r"^E\. Current Liabilities"],
        "comparability": COMPARABILITY_APPROXIMATE,
        "definition_note": "SBP total liabilities is the sum of non-current and current liability "
                           "sections; annual-report 'total liabilities' presentation can differ",
        "definitions": {
            "finsight": "Total liabilities (as reported or derived)",
            "sbp_fsa": "D. Non-Current Liabilities + E. Current Liabilities",
            "psx_dps": None,
        },
    },
    "TotalEquity": {
        "statement": "balance", "stage_b": "equity", "sbp": r"^C\. Shareholders' Equity",
        "comparability": COMPARABILITY_APPROXIMATE,
        "definition_note": "SBP equity includes revaluation surplus (C3); some annual-report equity "
                           "subtotals may exclude components that SBP includes",
        "definitions": {
            "finsight": "Shareholders' equity / total equity",
            "sbp_fsa": "C. Shareholders' Equity (includes revaluation surplus C3)",
            "psx_dps": None,
        },
    },
    "CurrentAssets": {
        "statement": "balance", "stage_b": "current_assets", "sbp": r"^B\. Current Assets",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Current assets",
            "sbp_fsa": "B. Current Assets",
            "psx_dps": None,
        },
    },
    "CurrentLiabilities": {
        "statement": "balance", "stage_b": "current_liabilities",
        "sbp": r"^E\. Current Liabilities",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Current liabilities",
            "sbp_fsa": "E. Current Liabilities",
            "psx_dps": None,
        },
    },
    "CashAndEquivalents": {
        "statement": "balance", "stage_b": "cash_and_cash_equivalents",
        "sbp": r"^1\. Cash & bank balance$",
        "comparability": COMPARABILITY_NOT_DIRECT,
        "definition_note": "SBP reports cash & bank balances; annual reports' cash "
                           "and cash equivalents may include short-term investments",
        "definitions": {
            "finsight": "Cash and cash equivalents",
            "sbp_fsa": "1. Cash & bank balance",
            "psx_dps": None,
        },
    },
    "LongTermBorrowings": {
        "statement": "balance", "stage_b": "long_term_borrowings",
        "sbp": r"^1\. Long term borrowings$",
        "comparability": COMPARABILITY_APPROXIMATE,
        "definitions": {
            "finsight": "Long-term borrowings",
            "sbp_fsa": "1. Long term borrowings",
            "psx_dps": None,
        },
    },
    "ShortTermBorrowings": {
        "statement": "balance", "stage_b": "short_term_borrowings",
        "sbp": r"^2\. Short term borrowings$",
        "comparability": COMPARABILITY_APPROXIMATE,
        "definitions": {
            "finsight": "Short-term borrowings",
            "sbp_fsa": "2. Short term borrowings",
            "psx_dps": None,
        },
    },
    "OperatingCashFlow": {
        "statement": "cash_flow", "stage_b": "operating_cash_flow",
        "sbp": r"^1\. Net cash flows from operating activities$",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Net cash from operating activities",
            "sbp_fsa": "1. Net cash flows from operating activities",
            "psx_dps": None,
        },
    },
    "InvestingCashFlow": {
        "statement": "cash_flow", "stage_b": "investing_cash_flow",
        "sbp": r"^2\. Net cash flows from investing activities$",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Net cash from investing activities",
            "sbp_fsa": "2. Net cash flows from investing activities",
            "psx_dps": None,
        },
    },
    "FinancingCashFlow": {
        "statement": "cash_flow", "stage_b": "financing_cash_flow",
        "sbp": r"^3\. Net cash flows from financing activities$",
        "comparability": COMPARABILITY_ALIGNED,
        "definitions": {
            "finsight": "Net cash from financing activities",
            "sbp_fsa": "3. Net cash flows from financing activities",
            "psx_dps": None,
        },
    },
    "NetChangeInCash": {
        "statement": "cash_flow", "stage_b": "net_change_in_cash",
        "sbp_sum": [r"^1\. Net cash flows from operating activities$",
                    r"^2\. Net cash flows from investing activities$",
                    r"^3\. Net cash flows from financing activities$"],
        "comparability": COMPARABILITY_APPROXIMATE,
        "definition_note": "SBP net change is the sum of the three cash-flow sections; annual reports "
                           "may also show exchange differences or other reconciling items",
        "definitions": {
            "finsight": "Net increase/(decrease) in cash",
            "sbp_fsa": "Sum of operating + investing + financing cash flows",
            "psx_dps": None,
        },
    },
}

# Total borrowings is the sum of the two borrowing lines on both sides (derived, see ratios)
DERIVED_METRICS = {"TotalBorrowings": ("LongTermBorrowings", "ShortTermBorrowings")}
RATIOS = {
    "GrossProfitMargin": ("GrossProfit", "Revenue", 100.0),
    "NetProfitMargin": ("NetIncome", "Revenue", 100.0),
    "CurrentRatio": ("CurrentAssets", "CurrentLiabilities", 1.0),
    "DebtToEquity": ("TotalLiabilities", "TotalEquity", 1.0),
    "ReturnOnAssets": ("NetIncome", "TotalAssets", 100.0),
    "ReturnOnEquity": ("NetIncome", "TotalEquity", 100.0),
}
CONSOLIDATED, STANDALONE = "consolidated", "standalone"

# How a status should be described in the UI / trust text (not the same as PDF re-read).
CLAIM_CLASSES = {
    "independent_publisher_agreement": (
        "Independent publisher agreement: another publisher reports a matching figure for the "
        "same company, period and reporting basis. This does not prove the issuer's accounting "
        "is correct; the publisher's figures also originate from issuer accounts."),
    "unresolved_disagreement": (
        "Unresolved disagreement: available independent publishers report a different figure "
        "after basis, period, currency and metric alignment. A disagreement is a discrepancy to "
        "review, not evidence of fraud."),
    "insufficient_evidence": (
        "Insufficient evidence: available sources do not support a reliable like-for-like "
        "comparison (missing stated basis/currency, unaligned metric definitions, or incomplete "
        "metadata)."),
    "basis_incompatible": (
        "Basis incompatible: the independent source's reporting basis differs from the figure "
        "being checked (e.g. standalone vs consolidated). A standalone figure never confirms a "
        "consolidated figure."),
    "period_incompatible": (
        "Period incompatible: the figure matches a different reporting period than the one labelled."),
    "restated_evidence": (
        "Restatement evidence: the independent source agrees with another published version of "
        "the same company-year figure (comparative column or prior source edition)."),
    "unavailable": (
        "Unavailable: no independent source publishes this metric/period for the company."),
}


def claim_class_for(status: str) -> str:
    return {
        VERIFIED: "independent_publisher_agreement",
        MISMATCH: "unresolved_disagreement",
        INSUFFICIENT: "insufficient_evidence",
        BASIS_MISMATCH: "basis_incompatible",
        PERIOD_MISMATCH: "period_incompatible",
        RESTATED: "restated_evidence",
        UNAVAILABLE: "unavailable",
    }.get(status, "unavailable")


def metric_comparability(metric: str) -> str:
    return (METRICS.get(metric) or {}).get("comparability") or COMPARABILITY_ALIGNED


def basis_group(basis: str | None) -> str | None:
    b = (basis or "").lower()
    if b == "consolidated":
        return CONSOLIDATED
    if b in ("separate", "unconsolidated", "standalone", "un-consolidated"):
        return STANDALONE
    return None


# --------------------------------------------------------------------------- records
@dataclass
class IndependentRecord:
    provider_id: str
    ticker: str
    metric: str
    fiscal_label: str              # as published: "FY25" / "2025"
    period_end: str | None         # derived from published fields, or None when not stated
    period_status: str             # "stated" | "label_only"
    basis: str | None              # "consolidated" | "standalone" | None
    basis_status: str              # "stated" | "not_stated"
    currency: str | None
    currency_status: str           # "stated" | "inferred" | "not_stated"
    scale: float | None
    value_as_published: float | None
    value: float | None            # rupees
    kind: str                      # "direct" | "calculated"
    locations: list[str]           # cell references / table positions
    url: str
    document_id: str               # edition / snapshot id
    retrieved_at: str | None
    last_modified: str | None
    content_sha256: str | None
    data_version: str
    label: str
    evidence_id: str = ""


@dataclass
class PrimaryFigure:
    ticker: str
    metric: str
    period: str
    period_end: str | None
    basis: str | None
    value: float | None
    scope: str                      # "report" (used by the report) | "supplementary"
    evidence_id: str | None
    observation_id: str | None
    document: str | None            # AR filing (reporting period of the source annual report)
    pdf_path: str | None
    pdf_page: int | None
    label: str | None
    designation: str | None         # current | comparative | report
    restated_flag: str | None = None
    alternatives: list[dict[str, Any]] = field(default_factory=list)


def _fy(period: str) -> int | None:
    m = re.fullmatch(r"FY(\d{4})", str(period or ""))
    return int(m.group(1)) if m else None


def _sbp_items(content: dict[str, Any]) -> list[dict[str, Any]]:
    return content.get("items") or []


def _sbp_find(items: list[dict[str, Any]], pattern: str) -> dict[str, Any] | None | str:
    hits = [i for i in items if re.search(pattern, i["item"])]
    if len(hits) > 1:
        return "ambiguous"
    return hits[0] if hits else None


def sbp_records(snap: dict[str, Any]) -> list[IndependentRecord]:
    content = snap["content"]
    items = _sbp_items(content)
    month = content.get("year_end_month")
    out = []
    for metric, spec in METRICS.items():
        patterns = [spec["sbp"]] if spec.get("sbp") else spec.get("sbp_sum") or []
        if not patterns:
            continue
        found = [_sbp_find(items, p) for p in patterns]
        if any(f is None or f == "ambiguous" for f in found):
            continue
        for fy in snap.get("fiscal_years") or []:
            cells = [f["values"].get(fy) for f in found]
            if any(c is None or c.get("value") is None for c in cells):
                value = None
            else:
                value = sum(c["value"] for c in cells)
            scale = snap.get("scale")
            end = sbp.period_end(fy, month or "")
            out.append(IndependentRecord(
                provider_id="sbp_fsa", ticker=snap["ticker"], metric=metric, fiscal_label=fy,
                period_end=end, period_status="stated" if end else "label_only",
                basis=basis_group(snap.get("basis")),
                basis_status="stated" if snap.get("basis") else "not_stated",
                currency=snap.get("currency"),
                currency_status="stated" if snap.get("currency") else "not_stated",
                scale=scale, value_as_published=value,
                value=value * scale if value is not None and scale else None,
                kind="direct" if len(found) == 1 else "calculated",
                locations=[f"'{snap['sheet']}'!{c['cell']}" for c in cells if c],
                url=snap["url"], document_id=f"SBP FSA {snap['edition']}",
                retrieved_at=snap.get("retrieved_at"), last_modified=snap.get("last_modified"),
                content_sha256=snap.get("content_sha256"), data_version=snap["edition"],
                label=" + ".join(f["item"] for f in found),
                evidence_id=f"SBPFSA:{snap['ticker']}:{snap['edition']}:{fy}:{metric}:"
                            f"{(snap.get('content_sha256') or '')[:12]}"))
    return out


def psx_records(snap: dict[str, Any]) -> list[IndependentRecord]:
    out = []
    for year, row in (snap.get("annual") or {}).items():
        for label, metric in psx.SOURCE_METRICS.items():
            raw = row.get(label)
            unscaled = label in (snap.get("unscaled_metrics") or [])
            scale = 1.0 if unscaled else snap.get("scale")
            out.append(IndependentRecord(
                provider_id="psx_dps", ticker=snap["ticker"], metric=metric, fiscal_label=year,
                period_end=None, period_status="label_only", basis=None, basis_status="not_stated",
                currency=snap.get("currency"),
                currency_status="inferred" if snap.get("currency") else "not_stated",
                scale=scale, value_as_published=raw,
                value=raw * scale if raw is not None and scale else None, kind="direct",
                locations=[f"#financials Annual table, column {year}, row '{label}'"],
                url=snap["url"], document_id=f"PSX DPS snapshot {snap['retrieved_at']}",
                retrieved_at=snap.get("retrieved_at"), last_modified=None,
                content_sha256=snap.get("section_sha256"), data_version=snap["retrieved_at"],
                label=label,
                evidence_id=psx._independent_evidence_id(snap, snap["ticker"], int(year), label) or ""))
    return out


def load_provider_records(ticker: str, *, psx_root: Path | None = None,
                          sbp_root: Path | None = None,
                          sbp_map: dict[str, Any] | None = None) -> dict[str, Any]:
    """Records and availability per provider for one company (stored snapshots only)."""
    ticker = ticker.upper()
    providers: dict[str, Any] = {}
    try:
        snap = psx.load_snapshot(ticker, psx_root)
        providers["psx_dps"] = {"available": True, "records": psx_records(snap),
                                "retrieved_at": snap.get("retrieved_at"), "url": snap.get("url"),
                                "content_sha256": snap.get("section_sha256"),
                                "years": sorted((snap.get("annual") or {}).keys()),
                                "unit_statement": snap.get("unit_statement"),
                                "disclaimer": snap.get("disclaimer"), "editions": ["live page snapshot"]}
    except FileNotFoundError:
        providers["psx_dps"] = {"available": False, "records": [], "reason": "no snapshot stored"}
    except psx.SnapshotError as error:
        providers["psx_dps"] = {"available": False, "records": [], "reason": f"invalid snapshot: {error}"}
    cmap = sbp_map if sbp_map is not None else sbp.load_company_map(
        (sbp_root / "company_map.json") if sbp_root else None)
    mapping = (cmap.get("mapped") or {}).get(ticker)
    if not mapping:
        why = ((cmap.get("unmapped") or {}).get(ticker) or {}).get("reason") or "company not in SBP coverage"
        providers["sbp_fsa"] = {"available": False, "records": [], "reason": f"not mapped: {why}"}
    else:
        records, editions, errors, meta = [], [], [], {}
        for edition in sbp.EDITIONS:
            try:
                snap = sbp.load_snapshot(ticker, edition, sbp_root)
            except FileNotFoundError:
                continue
            except sbp.SbpError as error:
                errors.append(f"{edition}: {error}")
                continue
            if snap["content"].get("organisation") != mapping["organisation"]:
                errors.append(f"{edition}: snapshot is for {snap['content'].get('organisation')!r}, "
                              f"not the mapped {mapping['organisation']!r}")
                continue
            records.extend(sbp_records(snap))
            editions.append(edition)
            meta.setdefault("retrieved_at", snap.get("retrieved_at"))
            meta.setdefault("url", snap.get("url"))
            meta.setdefault("unit_statement", snap.get("unit_statement"))
            meta.setdefault("basis_statement", snap.get("basis_statement"))
            meta.setdefault("year_end_month", snap["content"].get("year_end_month"))
            meta.setdefault("last_modified", snap.get("last_modified"))
            meta.setdefault("content_sha256", snap.get("content_sha256"))
        providers["sbp_fsa"] = {
            "available": bool(records), "records": records, "editions": editions,
            "organisation": mapping["organisation"], "match": mapping.get("match"),
            "reason": "; ".join(errors) if errors else (None if records else "no snapshot stored"),
            "years": sorted({r.fiscal_label for r in records}), **meta}
    return providers


# --------------------------------------------------------------------------- primary figures
def _comparative_end(current_end: str | None, year: int) -> str | None:
    return f"{year}{current_end[4:]}" if current_end and re.fullmatch(r"\d{4}-\d{2}-\d{2}", current_end) else None


def primary_figures(ticker: str, period: str, cleaned: dict[str, Any],
                    rows: Iterable[dict[str, str]]) -> list[PrimaryFigure]:
    """Report figures (cleaned records) plus every other annual-report figure of the same filing."""
    import stage_b_loader  # noqa: WPS433

    by_stage_b = {spec["stage_b"]: m for m, spec in METRICS.items() if spec.get("stage_b")}
    figures: list[PrimaryFigure] = []
    seen_obs, seen_keys = set(), set()
    report_basis = basis_group(cleaned.get("basis"))
    for rec in cleaned.get("records") or []:
        if rec.get("metric") not in METRICS:
            continue
        figures.append(PrimaryFigure(
            ticker=ticker, metric=rec["metric"], period=rec.get("period"),
            period_end=rec.get("period_end"), basis=report_basis, value=rec.get("value"),
            scope="report", evidence_id=rec.get("evidence_id"),
            observation_id=rec.get("observation_id"), document=rec.get("source"),
            pdf_path=rec.get("pdf_path"), pdf_page=rec.get("pdf_page"),
            label=rec.get("label_in_source"), designation="report"))
        if rec.get("observation_id"):
            seen_obs.add(rec["observation_id"])
        seen_keys.add((rec["metric"], rec.get("period"), report_basis))
    all_rows = [r for r in rows if r.get("ticker") == ticker]
    alternatives = defaultdict(list)  # (metric, period, basis) -> every AR version of the figure
    for row in all_rows:
        metric = by_stage_b.get(row.get("standardized_metric_name") or "")
        if not metric or (row.get("report_frequency") or "annual") != "annual" \
                or stage_b_loader.row_excluded(row):
            continue
        value, _ = stage_b_loader.row_value(row)
        if value is None:
            continue
        if row.get("period_designation") == "current":
            fig_period, end = row.get("reporting_period"), row.get("fiscal_year_end_date")
        else:
            label = row.get("comparative_period_label") or ""
            if not label.isdigit():
                continue
            fig_period = f"FY{label}"
            end = _comparative_end(row.get("fiscal_year_end_date"), int(label))
        group = basis_group(row.get("reporting_basis"))
        alternatives[(metric, fig_period, group)].append({
            "observation_id": row.get("observation_id"), "value": value,
            "document": (row.get("reporting_period") or "").replace("FY", "AR"),
            "designation": row.get("period_designation"),
            "restated": row.get("is_restated_comparative"),
            "pdf_path": row.get("source_pdf_relative_path"),
            "pdf_page": stage_b_loader._page(row)})
        if row.get("reporting_period") != period:
            continue  # supplementary figures come from the report's own filing only
        if row.get("observation_id") in seen_obs or (metric, fig_period, group) in seen_keys:
            continue
        seen_keys.add((metric, fig_period, group))
        figures.append(PrimaryFigure(
            ticker=ticker, metric=metric, period=fig_period, period_end=end, basis=group,
            value=value, scope="supplementary", evidence_id=row.get("observation_id"),
            observation_id=row.get("observation_id"),
            document=(row.get("reporting_period") or "").replace("FY", "AR"),
            pdf_path=row.get("source_pdf_relative_path"), pdf_page=stage_b_loader._page(row),
            label=row.get("original_reported_label"), designation=row.get("period_designation"),
            restated_flag=row.get("is_restated_comparative")))
    for fig in figures:
        fig.alternatives = [a for a in alternatives.get((fig.metric, fig.period, fig.basis), [])
                            if a["observation_id"] != fig.observation_id]
    return figures


# --------------------------------------------------------------------------- comparison
def _agrees(a: float | None, b: float | None, tol: float) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol + 1e-6


def _pct(diff: float, base: float) -> float | None:
    return round(100.0 * diff / base, 4) if base else None


# Rounding allowance in published units per cell. SBP: "Minor differences may occur in
# calculation due to rounding off at different stages of data processing" (Disclaimer note 2),
# so two units per cell; other providers: one unit (pure rounding of the published figure).
ROUNDING_UNITS = {"sbp_fsa": 2.0}
# Expense lines some sources print as negatives (brackets) and others as positives.
SIGN_CONVENTION_METRICS = {"CostOfRevenue"}


def _tolerance(rec: IndependentRecord) -> float:
    return (rec.scale or 1.0) * ROUNDING_UNITS.get(rec.provider_id, 1.0) * (len(rec.locations) or 1)


def _normalise_sign(metric: str, primary: float | None, source: float | None) -> tuple[float | None, bool]:
    """Primary value in the source's sign convention (expense lines only), and whether flipped."""
    if metric in SIGN_CONVENTION_METRICS and primary is not None and source is not None             and primary < 0 < source:
        return -primary, True
    return primary, False


def _record_for_period(records: list[IndependentRecord], fig: PrimaryFigure,
                       established: dict[str, Any] | None) -> tuple[IndependentRecord | None, str]:
    """The provider record for the figure's period and how the period was aligned."""
    year = _fy(fig.period)
    if fig.period_end:
        exact = [r for r in records if r.period_end == fig.period_end]
        if exact:
            return exact[0], "period end stated by the source matches"
    labelled = [r for r in records if r.period_status == "label_only" and r.fiscal_label == str(year)]
    if labelled:
        how = ("year label aligned through SBP agreement" if established
               else "year label only (period end not stated)")
        return labelled[0], how
    return None, "not published"


def compare(fig: PrimaryFigure, provider_id: str, records: list[IndependentRecord], *,
            peers: list[PrimaryFigure], established: dict[str, Any] | None,
            other_editions: list[IndependentRecord]) -> dict[str, Any]:
    """One provider's verdict on one annual-report figure."""
    meta = PROVIDERS[provider_id]
    base: dict[str, Any] = {"provider_id": provider_id, "provider": meta["name"],
                            "independence_class": meta["independence_class"],
                            "independent_value": None, "difference": None, "pct_difference": None,
                            "record": None, "period_alignment": None, "basis_alignment": None}

    def verdict(status: str, code: str, why: str, **extra: Any) -> dict[str, Any]:
        out = dict(base, status=status, reason_code=code, explanation=why, **extra)
        if status in (UNAVAILABLE, INSUFFICIENT) or code == "basis_differ":
            # not a like-for-like comparison (other basis, unconfirmed currency/basis, blank):
            # the source record stays for provenance, but no difference is reported
            out.update(difference=None, pct_difference=None, compared=False)
        else:
            out["compared"] = True
        return out

    metric_recs = [r for r in records if r.metric == fig.metric]
    if not records:
        return verdict(UNAVAILABLE, "provider_unavailable", "The provider has no data for this company.")
    if not metric_recs:
        return verdict(UNAVAILABLE, "metric_not_published", f"{meta['name']} does not publish {fig.metric}.")
    if fig.value is None:
        return verdict(UNAVAILABLE, "no_primary_value", "No annual-report value to compare.")
    rec, alignment = _record_for_period(metric_recs, fig, established)
    if rec is None:
        ends = sorted({f"{r.fiscal_label} = year ending {r.period_end}" if r.period_end
                       else r.fiscal_label for r in metric_recs})
        return verdict(UNAVAILABLE, "period_not_published",
                       f"{meta['name']} covers {'; '.join(ends)}; the year ending "
                       f"{fig.period_end or fig.period} is not published.")
    base.update(record=asdict(rec), period_alignment=alignment, independent_value=rec.value)
    if rec.value is None:
        return verdict(UNAVAILABLE, "value_blank", f"The source leaves {fig.metric} {rec.fiscal_label} blank.")
    tol = _tolerance(rec)
    value, flipped = _normalise_sign(fig.metric, fig.value, rec.value)
    diff = value - rec.value
    base.update(difference=diff, pct_difference=_pct(diff, rec.value), tolerance=tol,
                sign_normalised=flipped)
    sign_note = (" (the annual report prints this expense as a negative; compared as a positive "
                 "amount)" if flipped else "")

    # currency and unit: rupees only, from a stated (or SBP-established) currency and scale
    currency_ok = rec.currency == "PKR" and (rec.currency_status == "stated" or established)
    if not currency_ok or not rec.scale:
        return verdict(INSUFFICIENT, "currency_or_unit_unconfirmed",
                       f"The source's currency is {rec.currency_status} ({rec.currency or 'none'}) and "
                       f"its unit scale is {'stated' if rec.scale else 'unknown'}; no conversion "
                       "is attempted on unconfirmed metadata.")
    # basis
    src_basis, basis_how = rec.basis, rec.basis_status
    if src_basis is None and established:
        src_basis, basis_how = established["basis"], f"established ({established['how']})"
    other = next((p for p in peers if p.metric == fig.metric and p.period == fig.period
                  and p.basis not in (None, fig.basis) and p.value is not None), None)
    if src_basis is None:
        hint = ""
        if _agrees(value, rec.value, tol):
            hint = " Its value equals this figure, but agreement alone cannot establish the basis."
        elif other and _agrees(other.value, rec.value, tol):
            hint = f" Its value equals the annual report's {other.basis} figure."
        return verdict(INSUFFICIENT, "basis_not_established",
                       f"{meta['name']} does not state whether its figures are consolidated or "
                       f"standalone, and no source with a stated basis confirms it for {fig.period}." + hint,
                       basis_alignment="not established")
    base["basis_alignment"] = f"source {src_basis} ({basis_how}); annual report {fig.basis}"
    base["comparability"] = metric_comparability(fig.metric)
    other_value = _normalise_sign(fig.metric, other.value, rec.value)[0] if other else None
    if src_basis != fig.basis:
        # Never treat a standalone source value as confirmation of a consolidated figure (or
        # vice versa). Differing bases are Basis Mismatch, not Verified and not "missing data".
        if _agrees(value, rec.value, tol) and not (other and _agrees(other_value, rec.value, tol)):
            return verdict(BASIS_MISMATCH, "source_basis_contradicted",
                           f"The source labels its figures {src_basis}, but its {rec.fiscal_label} value "
                           f"equals the annual report's {fig.basis} figure: its stated basis is "
                           "contradicted for this item, so it verifies neither basis. A {src_basis} "
                           f"figure is never treated as confirmation of a {fig.basis} figure.")
        return verdict(BASIS_MISMATCH, "basis_differ",
                       f"Reporting bases differ: {meta['name']} publishes {src_basis} figures; this "
                       f"report figure is {fig.basis}. They are not compared as equivalent. "
                       f"No independent {fig.basis} value is available from this provider.")
    # Definitions that are not directly comparable: agreement is not verification.
    if metric_comparability(fig.metric) == COMPARABILITY_NOT_DIRECT:
        note = METRICS[fig.metric].get("definition_note") or "metric definitions are not aligned"
        if _agrees(value, rec.value, tol):
            return verdict(INSUFFICIENT, "definitions_not_aligned_even_if_close",
                           f"{meta['name']} reports a value within rounding of the annual-report "
                           f"figure, but {fig.metric} is not directly comparable ({note}). "
                           "Agreement is not treated as verification.")
        return verdict(INSUFFICIENT, "definitions_not_aligned",
                       f"{meta['name']} reports {rec.value:,.0f} PKR; the annual report shows "
                       f"{value:,.0f} PKR{sign_note} ({_pct(diff, rec.value):+.2f}%). "
                       f"{fig.metric} is not directly comparable across sources ({note}). "
                       "Status is Insufficient Evidence, not Verified and not a confirmed error.")
    if _agrees(value, rec.value, tol):
        return verdict(VERIFIED, "agrees_within_rounding",
                       f"{meta['name']} reports {rec.value:,.0f} PKR for {rec.fiscal_label} "
                       f"({rec.label}); the annual-report figure agrees within the rounding "
                       f"allowance (±{tol:,.0f} PKR){sign_note}. This is independent-publisher "
                       "agreement for the same basis and period, not proof that the issuer's "
                       "accounting is correct.")
    if other and _agrees(other_value, rec.value, tol):
        return verdict(BASIS_MISMATCH, "source_basis_contradicted",
                       f"The source labels its figures {src_basis}, but its value ({rec.value:,.0f}) "
                       f"equals the annual report's {other.basis} figure ({other.observation_id}), "
                       f"not this {fig.basis} figure.")
    for alt in fig.alternatives:
        if _agrees(_normalise_sign(fig.metric, alt["value"], rec.value)[0], rec.value, tol):
            return verdict(RESTATED, "source_matches_other_version",
                           f"The source agrees with the {alt['designation']} figure in "
                           f"{alt['document']} ({alt['observation_id']}: {alt['value']:,.0f}), not with "
                           f"this {fig.document} value ({fig.value:,.0f}): the figure was revised "
                           "between filings. The report's value is kept as published.",
                           restatement={"other_version": alt})
    for older in other_editions:
        if older.metric == fig.metric and older.period_end == rec.period_end and older.value is not None \
                and _agrees(value, older.value, tol) and not _agrees(older.value, rec.value, tol):
            return verdict(RESTATED, "provider_revised",
                           f"{older.document_id} reported {older.value:,.0f} PKR, which agrees with the "
                           f"annual report; the newer {rec.document_id} revised it to {rec.value:,.0f}. "
                           "The difference is a revision between source editions.",
                           restatement={"older_edition": asdict(older)})
    shifted = [r for r in metric_recs if r is not rec and r.value is not None and r.period_end
               and _agrees(value, r.value, tol)]
    if shifted:
        return verdict(PERIOD_MISMATCH, "matches_other_period",
                       f"The annual-report figure equals the source's {shifted[0].fiscal_label} value "
                       f"(period end {shifted[0].period_end}), not its {rec.fiscal_label} value.")
    note = METRICS[fig.metric].get("definition_note")
    return verdict(MISMATCH, "definition_may_differ" if note else "beyond_tolerance",
                   f"{meta['name']} reports {rec.value:,.0f} PKR; the annual report shows "
                   f"{value:,.0f} PKR{sign_note} ({_pct(diff, rec.value):+.2f}%), beyond ±{tol:,.0f} PKR. "
                   + (f"Note: {note}. " if note else "")
                   + "Unresolved disagreement after basis/period/unit alignment. A mismatch is a "
                     "discrepancy to review, not evidence of misstatement.")


AGGREGATE_ORDER = (VERIFIED, RESTATED, BASIS_MISMATCH, PERIOD_MISMATCH, INSUFFICIENT, UNAVAILABLE)


def aggregate(comparisons: list[dict[str, Any]]) -> tuple[str, str, str]:
    """One status per figure across providers (so providers are never double counted)."""
    statuses = {c["status"] for c in comparisons}
    if MISMATCH in statuses and VERIFIED in statuses:
        names = ", ".join(c["provider_id"] for c in comparisons if c["status"] == VERIFIED)
        return MISMATCH, "providers_disagree", f"Providers disagree (verified by {names})."
    if MISMATCH in statuses:
        m = next(c for c in comparisons if c["status"] == MISMATCH)
        return MISMATCH, m["reason_code"], m["explanation"]
    for status in AGGREGATE_ORDER:
        hit = next((c for c in comparisons if c["status"] == status), None)
        if hit:
            if status == VERIFIED:
                names = [c["provider"] for c in comparisons if c["status"] == VERIFIED]
                return VERIFIED, hit["reason_code"], (
                    f"Confirmed by {len(names)} independent provider(s): {'; '.join(names)}.")
            return status, hit["reason_code"], hit["explanation"]
    return UNAVAILABLE, "no_provider", "No independent provider covers this figure."


def _establish_psx(figures: list[PrimaryFigure], providers: dict[str, Any]) -> dict[str, Any]:
    """Company-years for which PSX's basis/currency/period is established through SBP."""
    out: dict[str, Any] = {}
    psx_recs = (providers.get("psx_dps") or {}).get("records") or []
    sbp_recs = (providers.get("sbp_fsa") or {}).get("records") or []
    newest = next(iter(sbp.EDITIONS))
    for fig in figures:
        if fig.basis != STANDALONE or fig.value is None or not fig.period_end:
            continue
        s = next((r for r in sbp_recs if r.metric == fig.metric and r.period_end == fig.period_end
                  and r.data_version == newest and r.value is not None), None)
        p = next((r for r in psx_recs if r.metric == fig.metric and r.fiscal_label == str(_fy(fig.period))
                  and r.value is not None), None)
        if s and p and s.basis == STANDALONE and _agrees(fig.value, s.value, _tolerance(s)) \
                and _agrees(p.value, s.value, max(_tolerance(p), _tolerance(s))):
            out.setdefault(fig.period, {
                "basis": STANDALONE, "currency": "PKR", "period_end": fig.period_end,
                "how": f"{fig.metric} {fig.period} equals SBP's stated un-consolidated Rs. figure "
                       f"({s.evidence_id}) and the annual report"})
    return out


def detect_republication(providers: dict[str, Any], figures: list[PrimaryFigure],
                         established: dict[str, Any]) -> list[dict[str, Any]]:
    """Two providers that also agree where both differ from the annual report share a source."""
    psx_recs = (providers.get("psx_dps") or {}).get("records") or []
    sbp_recs = [r for r in (providers.get("sbp_fsa") or {}).get("records") or []
                if r.data_version == next(iter(sbp.EDITIONS))]
    return [pairwise_assessment("psx_dps", psx_recs, "sbp_fsa", sbp_recs, figures, established)]


def pairwise_assessment(a_id: str, a_recs: list[IndependentRecord], b_id: str,
                        b_recs: list[IndependentRecord], figures: list[PrimaryFigure],
                        established: dict[str, Any]) -> dict[str, Any]:
    overlap = agree = shared_errors = 0
    for fig in figures:
        if fig.value is None or fig.basis != STANDALONE:
            continue
        a = next((r for r in a_recs if r.metric == fig.metric and (
            r.period_end == fig.period_end or (r.period_status == "label_only"
                                               and r.fiscal_label == str(_fy(fig.period))))), None)
        b = next((r for r in b_recs if r.metric == fig.metric and r.period_end == fig.period_end), None)
        if not a or not b or a.value is None or b.value is None:
            continue
        overlap += 1
        tol = max(_tolerance(a), _tolerance(b))
        if _agrees(a.value, b.value, tol):
            agree += 1
            if not _agrees(fig.value, a.value, tol):
                shared_errors += 1
    flagged = overlap >= 2 and shared_errors >= 1 and shared_errors * 2 >= overlap - agree + shared_errors
    return {"providers": [a_id, b_id], "overlapping_figures": overlap, "agreeing": agree,
            "agree_while_both_differ_from_annual_report": shared_errors,
            "possible_common_source": flagged,
            "assessment": ("possible republication / common upstream: they repeat each other's "
                           "departures from the annual report" if flagged else
                           "no sign of republication: where they agree they also agree with the "
                           "annual report" if overlap else "no overlapping figures to assess")}


def ratio_rows(figures: list[PrimaryFigure], by_figure: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    groups = defaultdict(dict)
    for i, fig in enumerate(figures):
        groups[(fig.period, fig.basis)].setdefault(fig.metric, (fig, by_figure.get(i)))
    for (period, basis), metrics in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        for name, (num, den, mult) in RATIOS.items():
            a, b = metrics.get(num), metrics.get(den)
            if not a or not b or a[0].value is None or not b[0].value:
                out.append({"ratio": name, "period": period, "basis": basis,
                            "classification": "Unavailable", "primary_value": None,
                            "independent_value": None, "inputs": [num, den],
                            "explanation": "an input is missing from the annual-report data"})
                continue
            primary = a[0].value / b[0].value * mult
            statuses = [(a[1] or {}).get("status"), (b[1] or {}).get("status")]
            ind_vals = [(a[1] or {}).get("independent_value"), (b[1] or {}).get("independent_value")]
            if all(s == VERIFIED for s in statuses):
                cls = "Calculated from independently verified figures"
            elif any(s == VERIFIED for s in statuses):
                cls = "Partially independent (not independently verified)"
            else:
                cls = "Calculated from primary-source figures only"
            independent = (ind_vals[0] / ind_vals[1] * mult
                           if cls.startswith("Calculated from independently") and ind_vals[1] else None)
            out.append({"ratio": name, "period": period, "basis": basis, "classification": cls,
                        "primary_value": round(primary, 4),
                        "independent_value": round(independent, 4) if independent is not None else None,
                        "inputs": [num, den], "input_statuses": statuses,
                        "explanation": ("both inputs independently verified" if independent is not None
                                        else f"input statuses: {num} {statuses[0]}, {den} {statuses[1]}")})
    return out


def metric_classification(providers: dict[str, Any]) -> list[dict[str, Any]]:
    """How each metric can be checked against an independent source, with definition notes."""
    published = defaultdict(set)
    for pid, prov in providers.items():
        for r in prov.get("records") or []:
            if r.value is not None:
                published[r.metric].add((pid, r.kind))
    rows = []
    for metric, spec in METRICS.items():
        kinds = published.get(metric) or set()
        comparability = spec.get("comparability") or COMPARABILITY_ALIGNED
        if comparability == COMPARABILITY_NOT_DIRECT:
            cls = ("Not directly comparable across sources — Insufficient Evidence even when "
                   "values are close (see definitions)")
        elif not spec.get("stage_b"):
            cls = "Independent value only (no annual-report figure in the dataset)" if kinds else "Unavailable"
        elif any(k == "direct" for _, k in kinds):
            cls = "Directly available from an independent source"
        elif kinds:
            cls = "Calculated from independently sourced figures"
        else:
            cls = "Annual-report (primary) figures only"
        rows.append({"metric": metric, "statement": spec["statement"], "classification": cls,
                     "comparability": comparability,
                     "providers": sorted({p for p, _ in kinds}),
                     "definition_note": spec.get("definition_note"),
                     "definitions": spec.get("definitions")})
    for metric, parts in DERIVED_METRICS.items():
        rows.append({"metric": metric, "statement": "balance",
                     "classification": "Calculated from independently sourced figures (sum of "
                                       + " + ".join(parts) + ")", "providers": ["sbp_fsa"],
                     "comparability": COMPARABILITY_APPROXIMATE,
                     "definition_note": "lease liabilities and current portions are not included",
                     "definitions": None})
    for ratio, (num, den, _) in RATIOS.items():
        rows.append({"metric": ratio, "statement": "ratio",
                     "classification": f"Calculated: {num} / {den} (independent only when both inputs are)",
                     "comparability": COMPARABILITY_ALIGNED,
                     "providers": [], "definition_note": None, "definitions": None})
    return rows


def _coverage(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def table(key):
        t: dict[str, Counter] = defaultdict(Counter)
        for r in rows:
            t[str(r[key])][r["status"]] += 1
        return {k: dict(v) for k, v in sorted(t.items())}

    by_provider: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        for c in r["comparisons"]:
            by_provider[c["provider_id"]][c["status"]] += 1
    counts = Counter(r["status"] for r in rows)
    return {"total": len(rows), "comparable": counts[VERIFIED] + counts[MISMATCH],
            "counts": {s: counts.get(s, 0) for s in STATUSES},
            "by_metric": table("metric"), "by_year": table("fiscal_year"),
            "by_basis": table("basis"), "by_provider": {k: dict(v) for k, v in by_provider.items()}}


def verify_report(ticker: str, period: str, cleaned: dict[str, Any], *,
                  stage_b_rows: Iterable[dict[str, str]] = (), psx_root: Path | None = None,
                  sbp_root: Path | None = None, sbp_map: dict[str, Any] | None = None,
                  providers: dict[str, Any] | None = None) -> dict[str, Any]:
    ticker = ticker.upper()
    rows = list(stage_b_rows)
    providers = providers or load_provider_records(ticker, psx_root=psx_root, sbp_root=sbp_root,
                                                   sbp_map=sbp_map)
    figures = primary_figures(ticker, period, cleaned, rows)
    established = _establish_psx(figures, providers)
    newest = next(iter(sbp.EDITIONS))
    results, by_figure = [], {}
    for i, fig in enumerate(figures):
        comps = []
        for pid in sorted(providers, key=lambda p: PROVIDERS[p]["rank"]):
            prov = providers[pid]
            recs = prov.get("records") or []
            current = [r for r in recs if pid != "sbp_fsa" or r.data_version == newest]
            older = [r for r in recs if pid == "sbp_fsa" and r.data_version != newest]
            if pid == "sbp_fsa" and not current and older:
                current, older = older, []
            comp = compare(fig, pid, current, peers=figures,
                           established=established.get(fig.period) if pid == "psx_dps" else None,
                           other_editions=older)
            if not prov.get("available") and comp["reason_code"] == "provider_unavailable":
                comp["explanation"] = f"{PROVIDERS[pid]['name']}: {prov.get('reason') or 'unavailable'}."
            comps.append(comp)
        status, code, why = aggregate(comps)
        # Only a like-for-like comparison supplies the row's independent value and difference;
        # an Unavailable / Insufficient row never shows another basis' or unconfirmed value.
        best = next((c for c in comps if c["status"] == status and c.get("compared")
                     and c.get("independent_value") is not None), {})
        claim = claim_class_for(status)
        row = {
            "company": ticker, "fiscal_year": fig.period, "metric": fig.metric, "scope": fig.scope,
            "basis": fig.basis, "period_end": fig.period_end, "status": status, "reason_code": code,
            "explanation": why, "primary_value": fig.value, "unit": "PKR", "currency": "PKR",
            "independent_value": best.get("independent_value"), "difference": best.get("difference"),
            "pct_difference": best.get("pct_difference"),
            "comparability": metric_comparability(fig.metric),
            "metric_definitions": (METRICS.get(fig.metric) or {}).get("definitions"),
            "claim_class": claim,
            "claim_class_label": CLAIM_CLASSES[claim],
            "original_evidence_id": fig.evidence_id, "original_observation_id": fig.observation_id,
            "independent_evidence_id": ((best.get("record") or {}).get("evidence_id")) or None,
            "primary_source": {"name": f"Annual report ({fig.document or 'issuer filing'})",
                               "document_reference": fig.pdf_path, "page": fig.pdf_page,
                               "label_in_source": fig.label, "basis": fig.basis,
                               "period_end": fig.period_end, "designation": fig.designation,
                               "independence_class": "original_annual_report",
                               "restated_flag": fig.restated_flag},
            "comparisons": comps,
        }
        by_figure[i] = {"status": status, "independent_value": row["independent_value"]
                        if status == VERIFIED else None}
        results.append(row)
    cov_report = _coverage([r for r in results if r["scope"] == "report"])
    provider_meta = []
    for pid in sorted(providers, key=lambda p: PROVIDERS[p]["rank"]):
        prov = {k: v for k, v in providers[pid].items() if k != "records"}
        provider_meta.append({**PROVIDERS[pid], **prov,
                              "independence_label": INDEPENDENCE_CLASSES[PROVIDERS[pid]["independence_class"]],
                              "basis_established_years": sorted(established) if pid == "psx_dps" else None})
    primary_provider = next((p for p in provider_meta if p.get("available")), provider_meta[0])
    return {
        "entity": ticker, "period": period, "method": METHOD,
        "providers": provider_meta,
        "source": {  # backward-compatible summary of the first available provider
            "source_name": primary_provider["name"], "publisher": primary_provider["publisher"],
            "url": primary_provider.get("url") or primary_provider["website"],
            "retrieved_at": primary_provider.get("retrieved_at"),
            "snapshot_sha256": primary_provider.get("content_sha256"),
            "available": any(p.get("available") for p in provider_meta),
            "error": None if any(p.get("available") for p in provider_meta)
            else "; ".join(f"{p['provider_id']}: {p.get('reason')}" for p in provider_meta),
            "live": False,
            "retrieval": "stored snapshots (no network access at report time)",
            "years_published": sorted({y for p in provider_meta for y in p.get("years") or []}),
            "disclaimer": next((p.get("disclaimer") for p in provider_meta if p.get("disclaimer")), None),
        },
        "report_basis": cleaned.get("basis"),
        "psx_basis_established": established,
        "results": results,
        "ratios": ratio_rows(figures, by_figure),
        "metric_classification": metric_classification(providers),
        "republication": detect_republication(providers, figures, established),
        "coverage": {"report": cov_report,
                     "all_figures": _coverage(results)},
        "summary": {
            "figures_checked": cov_report["total"],
            "counts": cov_report["counts"],
            "supplementary_verified": sum(1 for r in results if r["scope"] == "supplementary"
                                          and r["status"] == VERIFIED),
            "metrics_without_external_source": sorted(
                m["metric"] for m in metric_classification(providers)
                if m["classification"] in ("Annual-report (primary) figures only", "Unavailable")),
        },
        "claim_classes": CLAIM_CLASSES,
        "independence_note": (
            "Publisher agreement, not accounting certification: values come from SBP's statistical "
            "compilation and from the PSX Data Portal (Capital Stake), not from FinSight's "
            "extraction. Both publishers ultimately draw on issuer accounts, so a match is "
            "independent-publisher agreement with FinSight's figure for the same basis and period. "
            "It is not primary-source confirmation of the annual-report PDF (that is the separate "
            "PDF re-read layer), and it does not prove the company's accounting is correct. "
            "Standalone and consolidated figures are never treated as equivalent."),
    }


# --------------------------------------------------------------------------- cross-company coverage
def provider_history(ticker: str, providers: dict[str, Any]) -> dict[str, Any]:
    """Which years each provider publishes for one company (historical coverage, no values)."""
    out = {}
    for pid, prov in providers.items():
        recs = [r for r in prov.get("records") or [] if r.value is not None]
        out[pid] = {"available": bool(prov.get("available")),
                    "reason": prov.get("reason"),
                    "years": sorted({r.period_end or r.fiscal_label for r in recs}),
                    "metrics": len({r.metric for r in recs}),
                    "basis": sorted({r.basis or "not stated" for r in recs})}
    return out


def coverage_across_reports(reports: Iterable[tuple[str, str, dict[str, Any]]], *,
                            stage_b_rows: Iterable[dict[str, str]] = (),
                            tickers: Iterable[str] = (), psx_root: Path | None = None,
                            sbp_root: Path | None = None) -> dict[str, Any]:
    """Coverage summary for every generated report: totals and breakdowns by company, year,
    metric, provider and basis, plus each company's provider history. Counts only: no value is
    filled in, and an uncovered figure is counted as Unavailable, never as zero."""
    rows = list(stage_b_rows)
    cmap = sbp.load_company_map((sbp_root / "company_map.json") if sbp_root else None)
    report_rows, all_rows, per_report, history = [], [], [], {}
    for ticker, period, cleaned in reports:
        ticker = ticker.upper()
        providers = load_provider_records(ticker, psx_root=psx_root, sbp_root=sbp_root, sbp_map=cmap)
        history.setdefault(ticker, provider_history(ticker, providers))
        doc = verify_report(ticker, period, cleaned, stage_b_rows=rows, providers=providers)
        rep = [r for r in doc["results"] if r["scope"] == "report"]
        report_rows.extend(rep)
        all_rows.extend(doc["results"])
        per_report.append({"company": ticker, "period": period, "report_basis": doc.get("report_basis"),
                           "counts": doc["coverage"]["report"]["counts"],
                           "total": len(rep)})
    for ticker in tickers:
        ticker = ticker.upper()
        if ticker not in history:
            history[ticker] = provider_history(ticker, load_provider_records(
                ticker, psx_root=psx_root, sbp_root=sbp_root, sbp_map=cmap))

    def by_company(rs):
        t: dict[str, Counter] = defaultdict(Counter)
        for r in rs:
            t[r["company"]][r["status"]] += 1
        return {k: dict(v) for k, v in sorted(t.items())}

    rep_cov, all_cov = _coverage(report_rows), _coverage(all_rows)
    rep_cov["by_company"], all_cov["by_company"] = by_company(report_rows), by_company(all_rows)
    return {"method": METHOD, "reports": len(per_report), "per_report": per_report,
            "report_figures": rep_cov, "all_figures": all_cov,
            "provider_history": dict(sorted(history.items())),
            "providers": {pid: {k: v for k, v in meta.items()} for pid, meta in PROVIDERS.items()},
            "note": ("Report figures are the figures each report uses; all figures add the annual "
                     "report's other basis and comparative columns. Unavailable means no "
                     "independent source covers the figure; it is not a zero.")}
