"""Milestone 7 — reporting architecture labels and shared company/period navigation.

Does not merge Mid-1 / Mid-2 writers into the kernel. Provides coverage honesty,
validated deep-link helpers, and consistent report-type terminology only.
"""

from __future__ import annotations

from typing import Any

from platform_kernel.identity import get_company, list_companies

# Experimental Mid-1 sample-data coverage (independent of PSX registry).
MID1_SAMPLE_COMPANIES = ("AAPL", "MSFT", "GOOGL")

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
        "classification": "Primary FinSight consolidated financial intelligence report",
        "generation": "Synthesised from Trust, Causes, and CCAI adapters when available",
        "live": False,
        "notes": (
            "Primary product output. Module projections are views of structured findings, "
            "not independent report-writing engines."
        ),
    },
    "mid2": {
        "title": "SYS evidence-grounded reference report (Mid-2)",
        "report_type": "reference_report",
        "classification": "Research / reference report",
        "generation": "Pre-generated and retrieved from disk — not a live regeneration",
        "coverage": "SYS only · FY2024–FY2025",
        "live": False,
        "notes": "Existing gold report is viewed; /mid2 does not regenerate the multi-agent writer live.",
    },
    "mid1": {
        "title": "Experimental US sample-data report generator (Mid-1)",
        "report_type": "experimental_report",
        "classification": "Experimental / sample-data",
        "generation": "Optional template or LLM narrative over prepared US datasets",
        "coverage": "AAPL, MSFT, GOOGL only — not PSX Tier A",
        "live": True,
        "notes": "Not a general PSX financial report generator.",
    },
    "causes": {
        "title": "Anomaly Causes research browser",
        "report_type": "individual_report",
        "classification": "Independent research browser",
        "generation": "Reads frozen Cause Identification artefacts",
        "live": False,
        "notes": "Does not invoke frozen research pipelines at request time beyond read-only APIs.",
    },
    "ccai": {
        "title": "Cross-Company Intelligence research browser",
        "report_type": "individual_report",
        "classification": "Independent research browser",
        "generation": "Reads frozen CCAI Phase artefacts",
        "live": False,
        "notes": "Peer anomalies are not Mid-2 TotalLiabilities/Equity claims.",
    },
}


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
                "Valid PSX demo companies include SYS and Tier A cement names "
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
    """Validate reporting period against registry coverage for a company."""
    period_raw = (period or "").strip()
    if not period_raw or period_raw.upper() in {"ALL", "*"}:
        return {
            "ok": True,
            "period": None if not period_raw or period_raw.upper() in {"ALL", "*"} else period_raw.upper(),
            "filter": "ALL",
            "supplied": bool(period_raw) and period_raw.upper() not in {"ALL", "*"},
            "message": None,
        }

    company_check = validate_registry_company(company_id)
    if not company_check["ok"]:
        return {
            "ok": False,
            "period": period_raw.upper(),
            "supplied": True,
            "message": company_check["message"],
        }
    if not company_check.get("company_id"):
        return {
            "ok": True,
            "period": period_raw.upper(),
            "supplied": True,
            "message": "Period supplied without company; treated as a UI filter hint only.",
        }

    company = get_company(company_check["company_id"])
    assert company is not None
    matched = company.period(period_raw)
    if matched is None:
        labels = [p.label for p in company.periods]
        return {
            "ok": False,
            "period": period_raw.upper(),
            "supplied": True,
            "message": (
                f"Period '{period_raw}' is not in registry coverage for "
                f"{company.company_id}. Supported labels: {', '.join(labels) or '(none)'}."
            ),
            "supported_periods": labels,
        }
    return {
        "ok": True,
        "period": matched.label,
        "period_id": matched.period_id,
        "supplied": True,
        "filter": matched.label,
        "message": None,
        "supported_periods": [p.label for p in company.periods],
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
    return {
        "module": "mid1",
        "supported": False,
        "company_id": ticker,
        "supported_companies": list(MID1_SAMPLE_COMPANIES),
        **meta,
        "href": "/mid1",
        "message": (
            f"{ticker} is not supported by Mid-1. Mid-1 is an experimental US sample-data "
            f"report generator supporting only {', '.join(MID1_SAMPLE_COMPANIES)}. "
            "It is not a PSX / Financial Intelligence Dossier generator. "
            "Open Company Intelligence (/dossier) for registry companies such as KOHC."
        ),
    }


def mid2_coverage(company_id: str | None, period: str | None = None) -> dict[str, Any]:
    meta = MODULE_LABELS["mid2"]
    ticker = (company_id or "").strip().upper()
    period_u = (period or "").strip().upper()
    href = "/mid2"
    qs = []
    if ticker:
        qs.append(f"company={ticker}")
    if period_u and period_u not in {"ALL", "*"}:
        qs.append(f"period={period_u}")
    if qs:
        href = "/mid2?" + "&".join(qs)

    if not ticker or ticker == "SYS":
        period_ok = True
        period_message = None
        if period_u and period_u not in {"ALL", "*", "FY2024", "FY2025"}:
            period_ok = False
            period_message = (
                f"Mid-2 reference coverage is FY2024–FY2025 only; '{period_u}' is outside that window."
            )
        return {
            "module": "mid2",
            "supported": period_ok,
            "company_id": "SYS",
            "supported_companies": ["SYS"],
            "supported_periods": ["FY2024", "FY2025"],
            **meta,
            "href": href if ticker in ("", "SYS") else "/mid2",
            "message": period_message,
            "generation_status": "pre_generated_on_disk",
        }

    return {
        "module": "mid2",
        "supported": False,
        "company_id": ticker,
        "supported_companies": ["SYS"],
        "supported_periods": ["FY2024", "FY2025"],
        **meta,
        "href": "/mid2",
        "message": (
            f"Mid-2 is a SYS-only evidence-grounded reference report (FY2024–FY2025). "
            f"{ticker} is not covered. The existing gold report is retrieved from disk; "
            "it is not generated live for other companies."
        ),
        "generation_status": "pre_generated_on_disk",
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
    href = f"/causes/company/{company.company_id}"
    period_check = validate_registry_period(company.company_id, period)
    if not lane:
        return {
            "module": "causes",
            "supported": False,
            "company_id": company.company_id,
            **meta,
            "href": "/causes",
            "message": (
                f"Cause Identification is not integrated for {company.company_id}. "
                "Tier A cement companies are covered; SYS is Trust-only in the dossier."
            ),
        }
    if period and period_check.get("supplied") and not period_check["ok"]:
        return {
            "module": "causes",
            "supported": False,
            "company_id": company.company_id,
            **meta,
            "href": href,
            "message": period_check["message"],
        }
    return {
        "module": "causes",
        "supported": True,
        "company_id": company.company_id,
        "period": period_check.get("period"),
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
    href = f"/ccai/companies/{company.company_id}"
    period_check = validate_registry_period(company.company_id, period)
    if not lane:
        return {
            "module": "ccai",
            "supported": False,
            "company_id": company.company_id,
            **meta,
            "href": "/ccai",
            "message": (
                f"CCAI peer analysis is not integrated for {company.company_id}. "
                "Use Tier A companies in the Company Intelligence dossier."
            ),
        }
    if period and period_check.get("supplied") and not period_check["ok"]:
        return {
            "module": "ccai",
            "supported": False,
            "company_id": company.company_id,
            **meta,
            "href": href,
            "message": period_check["message"],
        }
    return {
        "module": "ccai",
        "supported": True,
        "company_id": company.company_id,
        "period": period_check.get("period"),
        **meta,
        "href": href,
        "message": None,
    }


def dossier_coverage(company_id: str | None, period: str | None = None) -> dict[str, Any]:
    meta = MODULE_LABELS["dossier"]
    check = validate_registry_company(company_id)
    if not check["supplied"]:
        href = "/dossier"
        return {
            "module": "dossier",
            "supported": True,
            "default": True,
            "company_id": "SYS",
            **meta,
            "href": href,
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
    qs = [f"company={company.company_id}"]
    if period_check.get("period"):
        qs.append(f"period={period_check['period']}")
    href = "/dossier?" + "&".join(qs)
    if period and period_check.get("supplied") and not period_check["ok"]:
        return {
            "module": "dossier",
            "supported": False,
            "company_id": company.company_id,
            **meta,
            "href": f"/dossier?company={company.company_id}",
            "message": period_check["message"],
            "supported_periods": period_check.get("supported_periods"),
        }
    return {
        "module": "dossier",
        "supported": True,
        "company_id": company.company_id,
        "period": period_check.get("period"),
        **meta,
        "href": href,
        "message": None,
        "supported_periods": [p.label for p in company.periods],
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
                "periods": [p.label for p in c.periods],
                "lanes": c.lanes,
            }
            for c in list_companies()
        ],
    }


def mid1_unsupported_error(ticker: str) -> str:
    return mid1_coverage(ticker)["message"]
