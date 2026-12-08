"""CCAI read-only HTTP route handlers (GET only)."""

from __future__ import annotations

from typing import Any, Callable

from flask import Blueprint, Response, request

from ..service_boundary import get_data_access
from .auth import auth_meta, require_ccai_view
from .responses import RESEARCH_LIMITATIONS, error, success
from .validators import (
    ValidationError,
    parse_companies_query,
    parse_finding_detail_query,
    parse_findings_query,
    parse_observations_query,
)


def _paginate(items: list[Any], page: int, page_size: int) -> tuple[list[Any], dict[str, Any]]:
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return items[start:end], {
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if page_size else 0,
    }


def _with_auth(handler: Callable):
    def wrapped(*args, **kwargs):
        gate = require_ccai_view(request)
        if not gate.ok:
            return error(
                gate.error_code or "UNAUTHORIZED",
                gate.error_message or "Unauthorized",
                status=gate.status,
            )
        try:
            return handler(*args, role=gate.role, **kwargs)
        except ValidationError as exc:
            return error(exc.code, exc.message, status=400)
        except Exception:  # noqa: BLE001 — never leak stack traces
            return error(
                "INTERNAL_ERROR",
                "CCAI request failed.",
                status=500,
            )

    wrapped.__name__ = handler.__name__
    return wrapped


def _company_public(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "company_id": row.get("company_id"),
        "ticker": row.get("canonical_ticker") or row.get("company_id"),
        "display_name": row.get("display_name"),
        "industry": row.get("industry"),
        "peer_sector": row.get("peer_sector"),
        "available_years": row.get("reporting_periods_available") or [],
        "available_reporting_bases": row.get("reporting_bases_available") or [],
        "ccai_available": row.get("ccai_available"),
        "report_trust_available": row.get("report_trust_available"),
        "transaction_intelligence_available": row.get(
            "transaction_intelligence_available"
        ),
        "research_status": {
            "shell_only": (row.get("ccai_flags") or {}).get("shell_only"),
            "catalogue_only_pdf": (row.get("ccai_flags") or {}).get(
                "catalogue_only_pdf"
            ),
            "phase17_experimental": (row.get("ccai_flags") or {}).get(
                "phase17_experimental"
            ),
            "layers": row.get("layers") or {},
        },
        "enterprise_tenant_association": row.get("enterprise_tenant_association"),
        "data_source_provenance": row.get("data_source_provenance"),
    }


def _observation_value_semantics(row: dict[str, Any]) -> dict[str, Any]:
    """Explain null analysis_value_pkr without coercing to zero (Phase 4.1 M2)."""
    oid = str(row.get("observation_id") or "")
    is_missing = bool(row.get("is_missing"))
    analysis = row.get("analysis_value_pkr")
    observed = row.get("observed_value_numeric")
    is_cmp = "_CMP_" in oid.upper()
    if is_missing:
        status = "missing"
        label = "missing"
        note = "Source marks this observation as missing; not displayed as zero."
    elif analysis is not None:
        status = "analysis_value_present"
        label = "analysis PKR"
        note = "Authoritative Stage B analysis_value_pkr."
    elif is_cmp:
        status = "comparative_no_analysis_pkr"
        label = "comparative (no analysis PKR)"
        note = (
            "Comparative-period row: analysis_value_pkr is absent. "
            "observed_value_numeric may still be present and is not an invented fill."
        )
    elif observed is not None:
        status = "observed_only_no_analysis_pkr"
        label = "observed only (no analysis PKR)"
        note = (
            "Numeric observed value exists but analysis_value_pkr is null. "
            "UI must not treat null analysis as zero."
        )
    else:
        status = "no_numeric_value"
        label = "no numeric value"
        note = "No analysis_value_pkr or observed_value_numeric."
    return {
        "status": status,
        "label": label,
        "note": note,
        "is_comparative_period": is_cmp,
        "has_analysis_value_pkr": analysis is not None,
        "has_observed_value_numeric": observed is not None,
    }


def _finding_public(row: dict[str, Any]) -> dict[str, Any]:
    oids = row.get("observation_ids") or []
    provenance = row.get("provenance") or {}
    linked = bool(oids)
    # Phase 14: evidence_available historically means observation-ID linkage only.
    linkage_label = (
        "observation_ids_linked"
        if linked
        else (
            "observation_ids_absent_historical"
            if row.get("corpus") == "phase14_peer"
            else "observation_ids_absent"
        )
    )
    return {
        "finding_id": row.get("finding_id"),
        "corpus": row.get("corpus"),
        "ticker": row.get("ticker") or row.get("company_id"),
        "company_name": row.get("company_name"),
        "reporting_year": row.get("financial_year"),
        "reporting_basis": row.get("reporting_basis"),
        "finding_type": row.get("finding_type"),
        "detector": row.get("detector"),
        "source_phase": row.get("source_phase"),
        "severity": row.get("severity"),
        "explanation": row.get("explanation"),
        "evidence_available": row.get("evidence_available"),
        "evidence_completeness": row.get("evidence_completeness"),
        "observation_available": linked,
        "observation_ids": oids,
        "observation_linkage": {
            "status": linkage_label,
            "linked": linked,
            "observation_id_count": len(oids),
            "limitation": provenance.get("oid_limitation"),
            "note": (
                "For Phase 14, evidence_available reflects non-empty "
                "source_observation_ids in the frozen CSV — not fabricated "
                "evidence rows. Standalone Phase 14 anomalies often lack OIDs."
                if row.get("corpus") == "phase14_peer"
                else None
            ),
        },
        "experimental": row.get("experimental"),
        "provenance": provenance,
        "disclaimer": (
            "Investigative anomaly signal only — not confirmed fraud."
        ),
    }


def register_routes(bp: Blueprint) -> None:
    @_with_auth
    def companies(role: str):
        q = parse_companies_query(request)
        access = get_data_access()
        rows = access.ccai_selectable_companies()
        finding_tickers = {
            f["ticker"] for f in access.list_findings() if f.get("ticker")
        }

        out = []
        for row in rows:
            pub = _company_public(row)
            ticker = pub["ticker"]
            has_findings = ticker in finding_tickers
            pub["finding_availability"] = has_findings
            pub["evidence_availability"] = has_findings

            if q["industry"] and (row.get("industry") or "").lower() != q["industry"].lower():
                continue
            if q["year"] is not None:
                years = set(row.get("reporting_periods_available") or [])
                if q["year"] not in years:
                    continue
            if q["basis"]:
                bases = {b.lower() for b in (row.get("reporting_bases_available") or [])}
                if q["basis"].lower() not in bases:
                    continue
            if q["finding_availability"] is not None and has_findings != q["finding_availability"]:
                continue
            out.append(pub)

        out.sort(key=lambda r: r["ticker"] or "")
        return success(
            {
                "companies": out,
                "count": len(out),
                "research_limitations": RESEARCH_LIMITATIONS,
            },
            meta={"auth": auth_meta(role), "ccai_selectable_only": True},
        )

    @_with_auth
    def company_detail(ticker: str, role: str):
        access = get_data_access()
        detail = access.company_detail(ticker.upper())
        if detail is None:
            return error("NOT_FOUND", "Company not found.", status=404)
        if not detail.get("ccai_available"):
            return error(
                "NOT_CCAI_AVAILABLE",
                "Company is not CCAI-selectable (shell, catalogue-only, or excluded).",
                status=404,
                details={
                    "ticker": ticker.upper(),
                    "research_status": {
                        "shell_only": (detail.get("ccai_flags") or {}).get("shell_only"),
                        "catalogue_only_pdf": (detail.get("ccai_flags") or {}).get(
                            "catalogue_only_pdf"
                        ),
                    },
                },
            )
        pub = _company_public(detail)
        pub.update(
            {
                "finding_counts_by_corpus": detail.get("finding_counts_by_corpus"),
                "observation_coverage": detail.get("observation_coverage"),
                "evidence_coverage": detail.get("evidence_coverage"),
                "research_limitations": detail.get("research_limitations"),
                "disclaimer": detail.get("disclaimer"),
            }
        )
        return success(pub, meta={"auth": auth_meta(role)})

    @_with_auth
    def findings(role: str):
        q = parse_findings_query(request)
        access = get_data_access()
        industry_map = {
            c["company_id"]: (c.get("industry") or "").lower()
            for c in access.companies()
        }
        records = access.list_findings(
            corpus=q["corpus"],
            company_id=q["ticker"],
            experimental=q["experimental"],
        )
        filtered = []
        for row in records:
            if q["year"] is not None and row.get("financial_year") != q["year"]:
                continue
            if q["basis"] and (row.get("reporting_basis") or "") != q["basis"]:
                continue
            if q["finding_type"] and (row.get("finding_type") or "") != q["finding_type"]:
                continue
            if q["severity"]:
                sev = row.get("severity")
                if sev is None or str(sev).lower() != q["severity"].lower():
                    continue
            if q["industry"]:
                ind = industry_map.get(row.get("company_id") or "", "")
                if ind != q["industry"].lower():
                    continue
            filtered.append(_finding_public(row))

        reverse = q["sort_order"] == "desc"
        sort_key = q["sort_by"]

        def _key(item: dict[str, Any]):
            if sort_key == "year":
                return item.get("reporting_year") or 0
            if sort_key == "ticker":
                return item.get("ticker") or ""
            if sort_key == "severity":
                return item.get("severity") or ""
            if sort_key == "corpus":
                return item.get("corpus") or ""
            if sort_key == "finding_type":
                return item.get("finding_type") or ""
            return item.get("finding_id") or ""

        filtered.sort(key=_key, reverse=reverse)
        page_items, page_meta = _paginate(filtered, q["page"], q["page_size"])
        page_meta["auth"] = auth_meta(role)
        page_meta["corpus_filter"] = q["corpus"]
        page_meta["corpus_note"] = (
            "Results may include multiple corpora when corpus is omitted; "
            "counts must not be treated as unique anomalies."
        )
        # Phase 4.1 — surface Phase 14 observation-linkage coverage (no fabrication).
        if q["corpus"] == "phase14_peer" or q["corpus"] is None:
            p14 = [
                f
                for f in access.list_findings(corpus="phase14_peer")
            ]
            linked_n = sum(1 for f in p14 if f.get("evidence_available"))
            page_meta["phase14_observation_linkage"] = {
                "total": len(p14),
                "observation_ids_linked": linked_n,
                "observation_ids_absent": len(p14) - linked_n,
                "conclusion": (
                    "EXPECTED historical limitation: standalone Phase 14 anomalies "
                    "lack source_observation_ids in the frozen CSV; consolidated "
                    "rows include them. Not synthetic evidence."
                ),
            }
        return success(
            {
                "findings": page_items,
                "research_limitations": RESEARCH_LIMITATIONS,
            },
            meta=page_meta,
        )

    @_with_auth
    def finding_detail(finding_id: str, role: str):
        q = parse_finding_detail_query(request)
        access = get_data_access()
        result = access.finding_detail(finding_id, corpus=q["corpus"])
        if result["status"] == "not_found":
            return error(
                "NOT_FOUND",
                result.get("message") or "Finding not found.",
                status=404,
                details={
                    k: result[k]
                    for k in ("corpora_available",)
                    if k in result
                },
            )
        if result["status"] == "ambiguous":
            return error(
                "AMBIGUOUS_FINDING_ID",
                result.get("message") or "Ambiguous finding ID.",
                status=409,
                details={
                    "finding_id": finding_id,
                    "corpora": result.get("corpora"),
                },
            )
        data = result["data"]
        data["finding"] = _finding_public(data["finding"])
        # Attach value semantics to linked observations (Phase 4.1 M2).
        enriched_obs = []
        for obs in data.get("observations") or []:
            if obs.get("unavailable"):
                enriched_obs.append(obs)
                continue
            row = dict(obs)
            row["value_semantics"] = _observation_value_semantics(row)
            enriched_obs.append(row)
        data["observations"] = enriched_obs
        return success(data, meta={"auth": auth_meta(role)})

    @_with_auth
    def evidence_detail(evidence_id: str, role: str):
        access = get_data_access()
        row = access.get_evidence(evidence_id)
        if row is None:
            return error("NOT_FOUND", "Evidence not found.", status=404)
        return success(
            {
                "evidence_id": row.get("evidence_id"),
                "finding_id": row.get("finding_id"),
                "observation_id": row.get("observation_id"),
                "company_id": row.get("company_id"),
                "reporting_year": row.get("financial_year"),
                "reporting_basis": row.get("reporting_basis"),
                "metric_name": row.get("metric_name"),
                "description": row.get("description"),
                "financial_value": row.get("financial_value"),
                "unit": row.get("unit"),
                "currency": row.get("currency"),
                "source_pdf_reference": row.get("pdf_relative_path"),
                "pdf_page": row.get("pdf_page"),
                "pdf_access": row.get("pdf_access"),
                "report_filename": row.get("report_filename"),
                "missing_fields": row.get("missing_fields") or [],
                "provenance": row.get("provenance") or {},
                "disclaimer": row.get("disclaimer"),
            },
            meta={"auth": auth_meta(role)},
        )

    @_with_auth
    def observations(role: str):
        q = parse_observations_query(request)
        access = get_data_access()
        rows = access.list_observations(
            company_id=q["ticker"],
            financial_year=q["year"],
            reporting_basis=q["basis"],
            metric=q["metric"],
        )
        public = [
            {
                "observation_id": r.get("observation_id"),
                "company_id": r.get("company_id"),
                "ticker": r.get("ticker"),
                "company_name": r.get("company_name"),
                "metric": r.get("metric_name"),
                "standardized_metric": r.get("standardized_metric_name"),
                "reporting_period": r.get("reporting_period"),
                "reporting_year": r.get("financial_year"),
                "reporting_basis": r.get("reporting_basis"),
                "observed_value_text": r.get("observed_value_text"),
                "observed_value_numeric": r.get("observed_value_numeric"),
                "analysis_value_pkr": r.get("analysis_value_pkr"),
                "unit": r.get("unit"),
                "currency": r.get("currency"),
                "is_missing": r.get("is_missing"),
                "quarantine_flag": r.get("quarantine_flag"),
                "value_semantics": _observation_value_semantics(r),
                "provenance": r.get("provenance") or {},
            }
            for r in rows
        ]
        reverse = q["sort_order"] == "desc"
        sort_by = q["sort_by"]

        def _okey(item: dict[str, Any]):
            if sort_by == "ticker":
                return item.get("ticker") or ""
            if sort_by == "year":
                return item.get("reporting_year") or 0
            if sort_by == "metric":
                return item.get("metric") or ""
            if sort_by == "basis":
                return item.get("reporting_basis") or ""
            return item.get("observation_id") or ""

        public.sort(key=_okey, reverse=reverse)
        page_items, page_meta = _paginate(public, q["page"], q["page_size"])
        page_meta["auth"] = auth_meta(role)
        return success({"observations": page_items}, meta=page_meta)

    @_with_auth
    def coverage(role: str):
        access = get_data_access()
        summary = access.coverage_summary()
        # Reference expectations (validation aids — response uses live counts)
        expected = {
            "research_universe": 34,
            "ccai_selectable": 33,
            "metadata_catalogue": 20,
            "phase13_unified": 313,
            "phase14_peer": 177,
            "phase17_experimental": 52,
            "observations": 8154,
        }
        live_counts = {
            "research_universe": summary.get("research_universe_count"),
            "ccai_selectable": summary.get("ccai_selectable_count"),
            "metadata_catalogue": summary.get("metadata_catalogue_count"),
            **(summary.get("finding_counts_by_corpus") or {}),
            "observations": summary.get("observation_count"),
        }
        discrepancies = {
            k: {"expected": expected[k], "actual": live_counts.get(k)}
            for k in expected
            if live_counts.get(k) != expected[k]
        }
        p14 = access.list_findings(corpus="phase14_peer")
        p14_linked = sum(1 for f in p14 if f.get("evidence_available"))
        phase14_linkage = {
            "total": len(p14),
            "observation_ids_linked": p14_linked,
            "observation_ids_absent": len(p14) - p14_linked,
            "standalone_absent_pattern": (
                "All Phase 14 standalone anomalies lack source_observation_ids "
                "in the frozen CSV; consolidated anomalies include them."
            ),
            "conclusion": (
                "EXPECTED historical limitation — not fabricated evidence. "
                "See data/ccai/derived/phase14_observation_linkage_v1.json."
            ),
        }
        return success(
            {
                **summary,
                "reference_expectations": expected,
                "discrepancies": discrepancies,
                "phase14_observation_linkage": phase14_linkage,
                "research_limitations": RESEARCH_LIMITATIONS,
            },
            meta={"auth": auth_meta(role)},
        )

    @_with_auth
    def health(role: str):
        access = get_data_access()
        payload = access.health()
        status_code = 200 if payload.get("status") == "ok" else 503
        return success(payload, meta={"auth": auth_meta(role)}, status=status_code)

    def _investigation_error(exc):
        return error(exc.code, exc.message, status=exc.status, details=exc.details)

    def _csv_arg(name: str) -> list[str]:
        raw = request.args.get(name) or ""
        return [p.strip() for p in raw.split(",") if p.strip()]

    def _years_arg() -> list[int] | None:
        years = _csv_arg("years")
        start, end = request.args.get("from"), request.args.get("to")
        try:
            out = [int(y.upper().removeprefix("FY")) for y in years]
            if start or end:
                lo = int(str(start or end).upper().removeprefix("FY"))
                hi = int(str(end or start).upper().removeprefix("FY"))
                if lo > hi:
                    raise ValidationError("INVALID_PERIOD_RANGE",
                                          "The period range starts after it ends.")
                if hi - lo > 50:
                    raise ValidationError("INVALID_PERIOD_RANGE", "The period range is too long.")
                out.extend(range(lo, hi + 1))
        except ValueError:
            raise ValidationError("INVALID_YEAR", "Reporting years must look like 2024 or FY2024.")
        return out or None

    @_with_auth
    def investigation_catalog(role: str):
        """CCAI companies with their frozen coverage and investigation eligibility."""
        from ..investigation_service import get_investigation_service

        return success(get_investigation_service().catalog(), meta={"auth": auth_meta(role)})

    @_with_auth
    def investigation_peers(role: str):
        from ..investigation_service import InvestigationError, get_investigation_service

        try:
            data = get_investigation_service().suggest_peers(request.args.get("primary") or "")
        except InvestigationError as exc:
            return _investigation_error(exc)
        return success(data, meta={"auth": auth_meta(role)})

    @_with_auth
    def investigation(role: str):
        """Assemble a cross-company investigation from the frozen CCAI outputs (read-only)."""
        from ..investigation_service import InvestigationError, get_investigation_service

        try:
            data = get_investigation_service().investigate(
                request.args.get("primary"), _csv_arg("peers"), _years_arg(),
                peer_mode=(request.args.get("peer_mode") or "manual").lower(),
            )
        except InvestigationError as exc:
            return _investigation_error(exc)
        return success(data, meta={"auth": auth_meta(role), "live_recomputation": False})

    @_with_auth
    def source_pdf(role: str):
        """Serve an annual-report PDF on the CCAI allowlist (inline, read-only)."""
        from ..pdf_source import PdfAccessError, read_allowlisted_pdf

        access = get_data_access()
        try:
            rel, data = read_allowlisted_pdf(request.args.get("path") or "", access._allowlist)
        except PdfAccessError:
            return error("PDF_NOT_ALLOWED", "This PDF is not cited as CCAI evidence.", status=403)
        if data is None:
            return error("PDF_UNAVAILABLE", "The annual report is not available on this machine "
                         "(neither data/raw nor data.zip holds it).", status=404)
        return Response(data, mimetype="application/pdf", headers={
            "Content-Disposition": f'inline; filename="{rel.rsplit("/", 1)[-1]}"',
            "X-Content-Type-Options": "nosniff",
        })

    # GET-only registration
    bp.add_url_rule("/investigation/catalog", view_func=investigation_catalog, methods=["GET"])
    bp.add_url_rule("/investigation/peers", view_func=investigation_peers, methods=["GET"])
    bp.add_url_rule("/investigation", view_func=investigation, methods=["GET"])
    bp.add_url_rule("/source-pdf", view_func=source_pdf, methods=["GET"])
    bp.add_url_rule("/companies", view_func=companies, methods=["GET"])
    bp.add_url_rule(
        "/companies/<ticker>", view_func=company_detail, methods=["GET"]
    )
    bp.add_url_rule("/findings", view_func=findings, methods=["GET"])
    bp.add_url_rule(
        "/findings/<finding_id>", view_func=finding_detail, methods=["GET"]
    )
    bp.add_url_rule(
        "/evidence/<evidence_id>", view_func=evidence_detail, methods=["GET"]
    )
    bp.add_url_rule("/observations", view_func=observations, methods=["GET"])
    bp.add_url_rule("/coverage", view_func=coverage, methods=["GET"])
    bp.add_url_rule("/health", view_func=health, methods=["GET"])
