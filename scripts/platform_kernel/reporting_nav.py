"""Milestone 7 — reporting architecture labels and shared company/period navigation.

Does not merge Mid-1 / Mid-2 writers into the kernel. Provides coverage honesty,
validated deep-link helpers, and consistent report-type terminology only.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from platform_kernel.adapters.cause_identification import (
    adapt_cause_identification,
    causes_artefacts_available,
)
from platform_kernel.adapters.ccai_peer import (
    adapt_ccai_peer,
    ccai_artefacts_available,
)
from platform_kernel.adapters.mid2_sys_trust import mid2_artefacts_available
from platform_kernel.identity import get_company, list_companies

# Experimental Mid-1 sample-data coverage (independent of PSX registry).
MID1_SAMPLE_COMPANIES = ("AAPL", "MSFT", "GOOGL")
MID2_SUPPORTED_PERIODS = ("FY2024", "FY2025")

REPORT_TYPES = {
    "analytical_finding": "Analytical finding",
    "individual_report": "Individual report",
    "reference_report": "Reference report",
    "experimental_report": "Experimental report",
    "financial_intelligence_dossier": "Financial Intelligence Dossier",
}

MODULE_LABELS = {
    "dossier": {
        "title": "Financial Intelligence Dossier",
        "report_type": "financial_intelligence_dossier",
        "report_type_label": REPORT_TYPES["financial_intelligence_dossier"],
        "classification": "Primary FinSight consolidated financial intelligence report",
        "generation": "Synthesised from Trust, Causes, and CCAI adapters when available",
        "live": False,
        "notes": (
            "Primary product output. Module projections are views of structured findings, "
            "not independent report-writing engines."
        ),
    },
    "mid2": {
        "title": "Evidence-grounded company reports (Mid-2)",
        "report_type": "reference_report",
        "report_type_label": REPORT_TYPES["reference_report"],
        "classification": "Research / reference report",
        "generation": (
            "SYS FY2025: curated reference report, pre-generated and retrieved from disk — not a "
            "live report-generation operation. Other eligible company-years: generated on demand "
            "from Stage B corrected observations (template writer)."
        ),
        "coverage": "SYS reference (FY2024–FY2025) + eligible Stage B company-years (Tiers 1–3)",
        "live": False,
        "notes": (
            "Coverage follows the eligibility registry "
            "(FinSight Final iteration/data/companies/eligibility_registry.json). The SYS gold "
            "report is retrieved from disk; /mid2 does not regenerate the multi-agent writer live."
        ),
    },
    "mid1": {
        "title": "Experimental US sample-data report generator (Mid-1)",
        "report_type": "experimental_report",
        "report_type_label": REPORT_TYPES["experimental_report"],
        "classification": "Experimental / sample-data",
        "generation": "Optional template or LLM narrative over prepared US-company sample datasets",
        "coverage": "AAPL, MSFT, GOOGL only — not a general PSX financial report generator",
        "live": True,
        "notes": "Results are based on its available prepared US-company dataset, not PSX Tier A filings.",
    },
    "causes": {
        "title": "Anomaly Causes research browser",
        "report_type": "individual_report",
        "report_type_label": REPORT_TYPES["individual_report"],
        "classification": "Independent research browser",
        "generation": "Reads frozen Cause Identification Phases 1–6 artefacts",
        "live": False,
        "notes": "Does not invoke frozen research pipelines at request time beyond read-only APIs.",
    },
    "ccai": {
        "title": "Cross-Company Intelligence research browser",
        "report_type": "individual_report",
        "report_type_label": REPORT_TYPES["individual_report"],
        "classification": "Independent research browser",
        "generation": "Reads frozen CCAI Phase 13–19 artefacts",
        "live": False,
        "notes": "Peer anomalies are not Mid-2 TotalLiabilities/Equity claims.",
    },
}


def _normalize_period(period: str | None) -> str:
    raw = (period or "").strip().upper()
    if raw in {"ALL", "*"}:
        return ""
    return raw


@lru_cache(maxsize=16)
def _actual_causes_periods(company_id: str) -> tuple[str, ...]:
    """Read-only lookup of actual Causes periods without running research pipelines."""
    company = get_company(company_id)
    if company is None or not company.lanes.get("cause_identification"):
        return ()
    if causes_artefacts_available():
        try:
            from cause_identification.phase7.presentation_data_service import get_service

            overview = get_service().company_overview(company.company_id)
            if overview and overview.get("periods"):
                return tuple(f"FY{int(y)}" for y in sorted(overview["periods"]))
        except Exception:
            pass
        try:
            adapted = adapt_cause_identification(company_id=company.company_id)
            found = sorted(
                {
                    str(f.get("reporting_period")).upper()
                    for f in adapted.get("findings") or []
                    if f.get("reporting_period")
                }
            )
            if found:
                return tuple(found)
        except Exception:
            pass
    return tuple(p.label for p in company.periods)


@lru_cache(maxsize=16)
def _actual_ccai_periods(company_id: str) -> tuple[str, ...]:
    """Read-only lookup of actual CCAI browser periods without running research pipelines."""
    company = get_company(company_id)
    if company is None or not company.lanes.get("ccai"):
        return ()
    try:
        from ccai.service_boundary import get_data_access

        row = get_data_access().company(company.company_id)
        years = (row or {}).get("reporting_periods_available") or []
        if years:
            return tuple(f"FY{int(y)}" for y in sorted(years))
    except Exception:
        pass
    if ccai_artefacts_available():
        try:
            adapted = adapt_ccai_peer(company_id=company.company_id)
            found = sorted(
                {
                    str(f.get("reporting_period")).upper()
                    for f in adapted.get("findings") or []
                    if f.get("reporting_period")
                }
            )
            if found:
                return tuple(found)
        except Exception:
            pass
    return tuple(p.label for p in company.periods)


@lru_cache(maxsize=16)
def _actual_ccai_dossier_periods(company_id: str) -> tuple[str, ...]:
    """Periods with Phase 14 peer anomalies adapted into the dossier."""
    company = get_company(company_id)
    if company is None or not company.lanes.get("ccai") or not ccai_artefacts_available():
        return ()
    try:
        adapted = adapt_ccai_peer(company_id=company.company_id)
        return tuple(
            sorted(
                {
                    str(f.get("reporting_period")).upper()
                    for f in adapted.get("findings") or []
                    if f.get("reporting_period")
                }
            )
        )
    except Exception:
        return ()


def actual_dossier_periods(company_id: str) -> list[str]:
    """Union of actual covered periods across integrated dossier modules."""
    company = get_company(company_id)
    if company is None:
        return []
    periods: set[str] = set()
    if company.company_id == "SYS" and mid2_artefacts_available():
        periods.update(MID2_SUPPORTED_PERIODS)
    periods.update(_actual_causes_periods(company.company_id))
    periods.update(_actual_ccai_dossier_periods(company.company_id))
    if not periods:
        periods.update(p.label for p in company.periods)
    return sorted(periods)


def validate_registry_company(company_id: str | None) -> dict[str, Any]:
    """Validate a company id against the platform registry."""
    raw = (company_id or "").strip()
    if not raw:
        return {
            "ok": True,
            "company_id": None,
            "supplied": False,
            "message": "No company parameter supplied; modules keep their defaults.",
        }
    company = get_company(raw)
    if company is None:
        return {
            "ok": False,
            "company_id": raw.upper(),
            "supplied": True,
            "message": (
                f"Company '{raw.upper()}' is not in the FinSight platform registry. "
                "Valid PSX registry companies include SYS and Tier A companies "
                "(FCCL, KML, KOHC, KTML, MLCF, NCL, NML, SFL)."
            ),
        }
    return {
        "ok": True,
        "company_id": company.company_id,
        "supplied": True,
        "company": company.to_dict(),
        "message": None,
    }


def validate_registry_period(company_id: str | None, period: str | None) -> dict[str, Any]:
    """Validate reporting period against actual module/registry coverage for a company."""
    period_raw = (period or "").strip()
    period_norm = _normalize_period(period_raw)
    if not period_norm:
        return {
            "ok": True,
            "period": None,
            "filter": "ALL",
            "supplied": False,
            "message": None,
        }

    company_check = validate_registry_company(company_id)
    if not company_check["ok"]:
        return {
            "ok": False,
            "period": period_norm,
            "supplied": True,
            "message": company_check["message"],
        }
    if not company_check.get("company_id"):
        return {
            "ok": True,
            "period": period_norm,
            "supplied": True,
            "message": "Period supplied without company; treated as a UI filter hint only.",
        }

    company = get_company(company_check["company_id"])
    assert company is not None
    supported_labels = actual_dossier_periods(company.company_id)
    matched = company.period(period_norm)
    if period_norm not in supported_labels and matched is None:
        return {
            "ok": False,
            "period": period_norm,
            "supplied": True,
            "message": (
                f"Period '{period_raw}' is outside actual module coverage for "
                f"{company.company_id}. Supported periods: {', '.join(supported_labels) or '(none)'}."
            ),
            "supported_periods": supported_labels,
        }
    resolved_label = matched.label if matched is not None else period_norm
    return {
        "ok": True,
        "period": resolved_label,
        "period_id": matched.period_id if matched is not None else f"{company.company_id}::{resolved_label}",
        "supplied": True,
        "filter": resolved_label,
        "message": None,
        "supported_periods": supported_labels,
    }


def mid1_coverage(company_id: str | None) -> dict[str, Any]:
    """Mid-1 keeps independent US sample coverage — never force PSX IDs into its pipeline."""
    ticker = (company_id or "").strip().upper()
    meta = MODULE_LABELS["mid1"]
    if not ticker:
        return {
            "module": "mid1",
            "supported": True,
            "default": True,
            "supported_companies": list(MID1_SAMPLE_COMPANIES),
            **meta,
            "href": "/mid1",
            "message": None,
        }
    if ticker in MID1_SAMPLE_COMPANIES:
        return {
            "module": "mid1",
            "supported": True,
            "company_id": ticker,
            "supported_companies": list(MID1_SAMPLE_COMPANIES),
            **meta,
            "href": f"/mid1?company={ticker}",
            "message": None,
        }
    in_registry = get_company(ticker) is not None
    dossier_hint = (
        f" Open Company Intelligence (/dossier?company={ticker}) for PSX registry analysis."
        if in_registry
        else " Open Company Intelligence (/dossier) for PSX registry companies such as SYS or KOHC."
    )
    return {
        "module": "mid1",
        "supported": False,
        "company_id": ticker,
        "in_platform_registry": in_registry,
        "supported_companies": list(MID1_SAMPLE_COMPANIES),
        **meta,
        "href": "/mid1",
        "dossier_href": f"/dossier?company={ticker}" if in_registry else "/dossier",
        "message": (
            f"{ticker} is not supported by Mid-1. Mid-1 is an experimental report generator "
            f"using prepared US-company sample datasets for {', '.join(MID1_SAMPLE_COMPANIES)} only. "
            "It is not a general PSX financial report generator, and results are based on its "
            f"available prepared dataset.{dossier_hint}"
        ),
    }


_MID2_REGISTRY = (
    Path(__file__).resolve().parents[2]
    / "FinSight Final iteration" / "data" / "companies" / "eligibility_registry.json"
)
_mid2_registry_cache: dict[str, Any] = {}


def _mid2_eligible_years(ticker: str) -> list[str]:
    """Eligible report-years for ``ticker`` from the Mid-2 eligibility registry (mtime-cached)."""
    try:
        mtime = _MID2_REGISTRY.stat().st_mtime
    except OSError:
        return []
    if _mid2_registry_cache.get("mtime") != mtime:
        try:
            data = json.loads(_MID2_REGISTRY.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        _mid2_registry_cache.clear()
        _mid2_registry_cache["mtime"] = mtime
        _mid2_registry_cache["years"] = {
            c.get("ticker"): sorted(y["period"] for y in c.get("years") or [])
            for c in data.get("companies") or []
        }
    return list(_mid2_registry_cache["years"].get(ticker) or [])


def mid2_coverage(company_id: str | None, period: str | None = None) -> dict[str, Any]:
    meta = MODULE_LABELS["mid2"]
    ticker = (company_id or "").strip().upper()
    period_u = _normalize_period(period)
    href = "/mid2"
    qs = []
    if ticker == "SYS":
        qs.append("company=SYS")
    if period_u in MID2_SUPPORTED_PERIODS:
        qs.append(f"period={period_u}")
    if qs and ticker in {"", "SYS"}:
        href = "/mid2?" + "&".join(qs)

    if not ticker or ticker == "SYS":
        period_ok = True
        period_message = None
        if period_u and period_u not in MID2_SUPPORTED_PERIODS:
            period_ok = False
            period_message = (
                f"Mid-2 reference coverage is FY2024–FY2025 only; '{period_u}' is outside that window."
            )
            href = "/mid2?company=SYS" if ticker == "SYS" else "/mid2"
        return {
            "module": "mid2",
            "supported": period_ok,
            "company_id": "SYS",
            "period": period_u if (period_u and period_ok) else None,
            "supported_companies": ["SYS"],
            "supported_periods": list(MID2_SUPPORTED_PERIODS),
            **meta,
            "href": href,
            "message": period_message,
            "generation_status": "pre_generated_on_disk",
        }

    eligible_years = _mid2_eligible_years(ticker)
    if eligible_years:
        period_ok = not period_u or period_u in eligible_years
        chosen = period_u if period_u and period_ok else eligible_years[-1]
        return {
            "module": "mid2",
            "supported": period_ok,
            "company_id": ticker,
            "period": chosen if period_ok else None,
            "supported_companies": [ticker],
            "supported_periods": eligible_years,
            **meta,
            "href": f"/mid2?company={ticker}&period={chosen}",
            "message": None if period_ok else (
                f"Mid-2 covers {ticker} for {', '.join(eligible_years)} only; "
                f"'{period_u}' is outside that window."
            ),
            "generation_status": "on_demand",
        }

    return {
        "module": "mid2",
        "supported": False,
        "company_id": ticker,
        "supported_companies": [],
        "supported_periods": [],
        **meta,
        "href": "/mid2",
        "message": (
            f"{ticker} is not covered: it has no eligible report-year in the Mid-2 eligibility "
            "registry (see the excluded-company reasons on /mid2)."
        ),
        "generation_status": "unsupported",
    }


def causes_coverage(company_id: str | None, period: str | None = None) -> dict[str, Any]:
    meta = MODULE_LABELS["causes"]
    check = validate_registry_company(company_id)
    if not check["supplied"]:
        return {
            "module": "causes",
            "supported": True,
            "default": True,
            **meta,
            "href": "/causes",
            "message": None,
        }
    if not check["ok"]:
        return {
            "module": "causes",
            "supported": False,
            **meta,
            "href": "/causes",
            "message": check["message"],
        }
    company = get_company(check["company_id"])
    assert company is not None
    lane = bool(company.lanes.get("cause_identification"))
    base_href = f"/causes/company/{company.company_id}"
    if not lane:
        return {
            "module": "causes",
            "supported": False,
            "company_id": company.company_id,
            "supported_periods": [],
            **meta,
            "href": "/causes",
            "message": (
                f"Cause Identification is not integrated for {company.company_id}. "
                "Tier A cement/textile companies are covered; SYS is Trust-only in the dossier."
            ),
        }

    supported_periods = list(_actual_causes_periods(company.company_id))
    period_u = _normalize_period(period)
    if period_u and period_u not in supported_periods:
        return {
            "module": "causes",
            "supported": False,
            "company_id": company.company_id,
            "supported_periods": supported_periods,
            **meta,
            "href": base_href,
            "message": (
                f"Causes analysis for {company.company_id} covers "
                f"{', '.join(supported_periods) or 'no periods'} only; '{period_u}' is not covered."
            ),
        }

    href = f"{base_href}?period={period_u}" if period_u else base_href
    return {
        "module": "causes",
        "supported": True,
        "company_id": company.company_id,
        "period": period_u or None,
        "supported_periods": supported_periods,
        **meta,
        "href": href,
        "message": None,
    }


def ccai_coverage(company_id: str | None, period: str | None = None) -> dict[str, Any]:
    meta = MODULE_LABELS["ccai"]
    check = validate_registry_company(company_id)
    if not check["supplied"]:
        return {
            "module": "ccai",
            "supported": True,
            "default": True,
            **meta,
            "href": "/ccai",
            "message": None,
        }
    if not check["ok"]:
        return {
            "module": "ccai",
            "supported": False,
            **meta,
            "href": "/ccai",
            "message": check["message"],
        }
    company = get_company(check["company_id"])
    assert company is not None
    lane = bool(company.lanes.get("ccai"))
    base_href = f"/ccai/companies/{company.company_id}"
    if not lane:
        return {
            "module": "ccai",
            "supported": False,
            "company_id": company.company_id,
            "supported_periods": [],
            **meta,
            "href": "/ccai",
            "message": (
                f"CCAI peer analysis is not integrated for {company.company_id}. "
                "Use Tier A companies in the Company Intelligence dossier."
            ),
        }

    supported_periods = list(_actual_ccai_periods(company.company_id))
    dossier_periods = list(_actual_ccai_dossier_periods(company.company_id))
    period_u = _normalize_period(period)
    if period_u and period_u not in supported_periods:
        return {
            "module": "ccai",
            "supported": False,
            "company_id": company.company_id,
            "supported_periods": supported_periods,
            "dossier_anomaly_periods": dossier_periods,
            **meta,
            "href": base_href,
            "message": (
                f"CCAI coverage for {company.company_id} spans "
                f"{', '.join(supported_periods) or 'no periods'}; '{period_u}' is not covered."
            ),
        }

    href = f"{base_href}?period={period_u}" if period_u else base_href
    note = None
    if period_u and dossier_periods and period_u not in dossier_periods:
        note = (
            f"CCAI company research covers {period_u}, while Phase 14 peer anomaly findings "
            f"in the dossier appear in {', '.join(dossier_periods)}."
        )
    return {
        "module": "ccai",
        "supported": True,
        "company_id": company.company_id,
        "period": period_u or None,
        "supported_periods": supported_periods,
        "dossier_anomaly_periods": dossier_periods,
        **meta,
        "href": href,
        "message": note,
    }


def dossier_coverage(company_id: str | None, period: str | None = None) -> dict[str, Any]:
    meta = MODULE_LABELS["dossier"]
    check = validate_registry_company(company_id)
    if not check["supplied"]:
        return {
            "module": "dossier",
            "supported": True,
            "default": True,
            "company_id": "SYS",
            "supported_periods": actual_dossier_periods("SYS"),
            **meta,
            "href": "/dossier",
            "message": None,
        }
    if not check["ok"]:
        return {
            "module": "dossier",
            "supported": False,
            **meta,
            "href": "/dossier",
            "message": check["message"],
        }
    company = get_company(check["company_id"])
    assert company is not None
    period_check = validate_registry_period(company.company_id, period)
    supported_periods = actual_dossier_periods(company.company_id)
    if period and period_check.get("supplied") and not period_check["ok"]:
        return {
            "module": "dossier",
            "supported": False,
            "company_id": company.company_id,
            **meta,
            "href": f"/dossier?company={company.company_id}",
            "message": period_check["message"],
            "supported_periods": supported_periods,
        }
    qs = [f"company={company.company_id}"]
    if period_check.get("period"):
        qs.append(f"period={period_check['period']}")
    href = "/dossier?" + "&".join(qs)
    return {
        "module": "dossier",
        "supported": True,
        "company_id": company.company_id,
        "period": period_check.get("period"),
        **meta,
        "href": href,
        "message": None,
        "supported_periods": supported_periods,
    }


def build_context(company_id: str | None = None, period: str | None = None) -> dict[str, Any]:
    """Unified navigation contract for dossier ↔ research modules."""
    company_check = validate_registry_company(company_id)
    period_check = validate_registry_period(
        company_check.get("company_id") if company_check.get("ok") else company_id,
        period,
    )
    modules = {
        "dossier": dossier_coverage(company_id, period),
        "mid2": mid2_coverage(company_id, period),
        "mid1": mid1_coverage(company_id),
        "causes": causes_coverage(company_id, period),
        "ccai": ccai_coverage(company_id, period),
    }
    return {
        "company": company_check,
        "period": period_check,
        "modules": modules,
        "report_types": REPORT_TYPES,
        "primary_product": MODULE_LABELS["dossier"]["title"],
        "legacy_poc": {
            "visible": False,
            "path": "report_generator.py",
            "note": (
                "Legacy POC uses fictional companies and sample revenue edits. "
                "It is not an official FinSight analytical report and is not linked in product navigation."
            ),
        },
        "registry_companies": [
            {
                "company_id": c.company_id,
                "display_name": c.display_name,
                "periods": actual_dossier_periods(c.company_id),
                "lanes": c.lanes,
            }
            for c in list_companies()
        ],
    }


def mid1_unsupported_error(ticker: str) -> str:
    return mid1_coverage(ticker)["message"]
