"""Mid-2 Trust adapter → FindingEnvelope.

Reads existing Mid-2 verification / metrics artefacts (same files Mid-2 UI uses).
Does **not** recalculate ratios or re-run verification.

Path resolution:
- SYS + FY2025 (default) → legacy curated gold under ``FinSight Final iteration/data/{metrics,claims,...}``
- Any other company-year → ``FinSight Final iteration/data/companies/<TICKER>/<PERIOD>/``

``adapt_mid2_sys_trust`` remains a SYS FY2025 convenience wrapper for Milestone 1 tests.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from platform_kernel.finding_envelope import EvidenceReference, FindingEnvelope
from platform_kernel.identity import CompanyIdentity, require_company
from platform_kernel.metrics_dictionary import resolve_mid2_metric
from platform_kernel.validation import validate_finding

REPO_ROOT = Path(__file__).resolve().parents[3]
MID2_DATA = REPO_ROOT / "FinSight Final iteration" / "data"
COMPANIES = MID2_DATA / "companies"

# Legacy SYS FY2025 gold (Milestone 1 baseline).
SYS_METRICS_JSON = MID2_DATA / "metrics" / "SYS_metrics.json"
SYS_CLAIMS_JSON = MID2_DATA / "claims" / "SYS_FY2025_claims.json"
SYS_CLEAN_JSON = MID2_DATA / "clean" / "SYS_cleaned.json"
SYS_VERIFY_JSON = MID2_DATA / "verification" / "SYS_FY2025_verification.json"
SYS_INDEPENDENT_VERIFY_JSON = MID2_DATA / "verification" / "SYS_FY2025_independent_verification.json"
SYS_REFERENCE_JSON = MID2_DATA / "reference" / "SYS_independent_reference.json"
SYS_REPORT_TXT = MID2_DATA / "reports" / "generated" / "SYS_FY2025_report.txt"

# Backward-compatible aliases used by older imports / health checks.
METRICS_JSON = SYS_METRICS_JSON
CLAIMS_JSON = SYS_CLAIMS_JSON
CLEAN_JSON = SYS_CLEAN_JSON
VERIFY_JSON = SYS_VERIFY_JSON
INDEPENDENT_VERIFY_JSON = SYS_INDEPENDENT_VERIFY_JSON
REFERENCE_JSON = SYS_REFERENCE_JSON
REPORT_TXT = SYS_REPORT_TXT

_TICKER_RE = re.compile(r"^[A-Z0-9]{1,12}$")
_PERIOD_RE = re.compile(r"^FY20\d{2}$")
DEFAULT_SYS_PERIOD = "FY2025"


def _norm_ticker(company_id: str) -> str:
    text = (company_id or "").strip().upper()
    if not _TICKER_RE.match(text):
        raise ValueError(f"Invalid company_id/ticker: {company_id!r}")
    return text


def _norm_period(period: str | None, *, default: str = DEFAULT_SYS_PERIOD) -> str:
    text = (period or default).strip().upper()
    if not _PERIOD_RE.match(text):
        raise ValueError(f"Invalid reporting period: {period!r} (expected FYxxxx)")
    return text


def is_legacy_sys_gold(ticker: str, period: str) -> bool:
    return ticker == "SYS" and period == DEFAULT_SYS_PERIOD


def resolve_mid2_artefact_paths(company_id: str, period: str | None = None) -> dict[str, Path]:
    """Return artefact paths for a company-year without loading them."""
    ticker = _norm_ticker(company_id)
    period_id = _norm_period(period, default=DEFAULT_SYS_PERIOD if ticker == "SYS" else DEFAULT_SYS_PERIOD)
    if is_legacy_sys_gold(ticker, period_id):
        return {
            "metrics": SYS_METRICS_JSON,
            "claims": SYS_CLAIMS_JSON,
            "cleaned": SYS_CLEAN_JSON,
            "verification": SYS_VERIFY_JSON,
            "independent_verification": SYS_INDEPENDENT_VERIFY_JSON,
            "reference": SYS_REFERENCE_JSON,
            "report": SYS_REPORT_TXT,
        }
    base = COMPANIES / ticker / period_id
    stem = f"{ticker}_{period_id}"
    return {
        "metrics": base / f"{stem}_metrics.json",
        "claims": base / f"{stem}_claims.json",
        "cleaned": base / f"{stem}_cleaned.json",
        "verification": base / f"{stem}_verification.json",
        "independent_verification": base / f"{stem}_independent_verification.json",
        "reference": base / f"{stem}_independent_reference.json",
        "report": base / f"{stem}_report.txt",
    }


def required_artefact_keys() -> tuple[str, ...]:
    return ("metrics", "claims", "cleaned", "verification")


def mid2_artefacts_available_for(company_id: str, period: str | None = None) -> bool:
    paths = resolve_mid2_artefact_paths(company_id, period)
    return all(paths[key].is_file() for key in required_artefact_keys())


def missing_artefacts_for(company_id: str, period: str | None = None) -> list[str]:
    paths = resolve_mid2_artefact_paths(company_id, period)
    return [key for key in required_artefact_keys() if not paths[key].is_file()]


def mid2_artefacts_available() -> bool:
    """Backward-compatible: SYS FY2025 gold presence."""
    return mid2_artefacts_available_for("SYS", DEFAULT_SYS_PERIOD)


def missing_artefacts() -> list[str]:
    """Backward-compatible: missing SYS FY2025 gold keys."""
    return missing_artefacts_for("SYS", DEFAULT_SYS_PERIOD)


def list_available_trust_periods(company_id: str) -> list[str]:
    """Periods under companies/<T>/ that have required Mid-2 trust artefacts.

    For SYS, also includes FY2025 when legacy gold is present.
    """
    ticker = _norm_ticker(company_id)
    periods: list[str] = []
    if ticker == "SYS" and mid2_artefacts_available_for("SYS", DEFAULT_SYS_PERIOD):
        periods.append(DEFAULT_SYS_PERIOD)
    base = COMPANIES / ticker
    if base.is_dir():
        for child in sorted(base.iterdir()):
            if not child.is_dir():
                continue
            period = child.name.upper()
            if not _PERIOD_RE.match(period):
                continue
            if period in periods:
                continue
            if mid2_artefacts_available_for(ticker, period):
                periods.append(period)
    return periods


def default_trust_period(company_id: str) -> str | None:
    """Prefer FY2025 when artefacts exist; else latest available period."""
    periods = list_available_trust_periods(company_id)
    if not periods:
        return None
    if DEFAULT_SYS_PERIOD in periods:
        return DEFAULT_SYS_PERIOD
    return periods[-1]


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return path.name


def _status_from_mid2(status: str | None) -> str:
    """Map a Mid-2 *label* to a FindingEnvelope status (legacy / single-field)."""
    mapping = {
        "Supported": "supported",
        "Contradicted": "contradicted",
        "Unverifiable": "unverifiable",
        "Inconclusive": "inconclusive",
    }
    if not status:
        return "informational"
    return mapping.get(status, "informational")


# UI / analyst-facing labels for claim verification honesty (dossier).
CLAIM_VERIFICATION_DISPLAY: dict[str, str] = {
    "supported": "Supported by available evidence",
    "contradicted": "Contradicted",
    "inconclusive": "PDF verification inconclusive",
    "unverifiable": "Not verified",
    "not_checked": "Verification unavailable",
    "unavailable": "Verification unavailable",
    "informational": "Informational",
}


def _norm_mid2_label(value: Any) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    if not text:
        return None
    return text


def claim_verification_honesty(row: dict[str, Any]) -> dict[str, Any]:
    """Separate Mid-2 claim agreement from PDF coverage / outcome.

    Reads only fields present on Mid-2 independent/generation verification rows.
    Does not invent PDF results or change Mid-2 artefact JSON.

    Envelope ``status`` is the *honest interpretation for the dossier*:
    - ``supported`` only when PDF outcome is Supported (evidence-backed).
    - ``contradicted`` when Mid-2 or PDF reports Contradicted.
    - ``inconclusive`` when PDF outcome is Unverifiable / inconclusive text
      (even if the reference store still says Supported).
    - ``unverifiable`` when Mid-2 status is Unverifiable without a clearer PDF signal.
    - ``not_checked`` / ``unavailable`` when PDF verification is absent or empty.
    """
    mid2_status = _norm_mid2_label(row.get("status"))
    ref_status = _norm_mid2_label(row.get("reference_store_status")) or mid2_status
    mode = _norm_mid2_label(row.get("verification_mode"))
    reason = str(row.get("reason") or "")

    pdf = row.get("pdf_verification")
    pdf_present = isinstance(pdf, dict) and bool(pdf)
    pdf_outcome = _norm_mid2_label(pdf.get("outcome")) if pdf_present else None
    pdf_method = _norm_mid2_label(pdf.get("method")) if pdf_present else None
    pdf_independence = _norm_mid2_label(pdf.get("independence")) if pdf_present else None
    evidence_basis = _norm_mid2_label(pdf.get("evidence_basis")) if pdf_present else None
    pdf_explanation = (
        str(pdf.get("explanation") or "").strip() if pdf_present else ""
    )

    # Agreement = Mid-2 / reference-store claim comparison (may be limited_independence).
    agreement_status = _status_from_mid2(ref_status or mid2_status)

    # Evidence coverage from existing Mid-2 fields only.
    if not pdf_present:
        evidence_coverage = "pdf_not_checked"
    elif evidence_basis in {None, "", "none"}:
        evidence_coverage = "missing_pdf_evidence"
    elif evidence_basis == "pdf_only":
        evidence_coverage = "pdf_only"
    elif evidence_basis == "mixed":
        evidence_coverage = "partial_pdf_evidence"
    else:
        evidence_coverage = str(evidence_basis)

    pdf_outcome_status = (
        _status_from_mid2(pdf_outcome) if pdf_outcome else "not_checked"
    )
    # Mid-2 uses Unverifiable for inconclusive PDF ratio reads — map to inconclusive
    # when the reason/explanation indicates an inconclusive check.
    inconclusive_hint = (
        "inconclusive" in reason.lower()
        or "inconclusive" in pdf_explanation.lower()
        or (pdf_outcome == "Unverifiable" and evidence_basis in {None, "", "none"})
    )
    if pdf_outcome == "Unverifiable" and inconclusive_hint:
        pdf_outcome_status = "inconclusive"

    # Honest envelope status (must not treat reference agreement alone as fully verified).
    if mid2_status == "Contradicted" or pdf_outcome == "Contradicted":
        envelope_status = "contradicted"
    elif pdf_outcome == "Supported":
        envelope_status = "supported"
    elif not pdf_present:
        # No nested PDF block — do not upgrade reference agreement to full support.
        if mid2_status == "Contradicted":
            envelope_status = "contradicted"
        elif mid2_status == "Unverifiable":
            envelope_status = "unverifiable"
        elif mid2_status == "Supported":
            envelope_status = "not_checked"
        else:
            envelope_status = "unavailable"
    elif pdf_outcome_status == "inconclusive" or pdf_outcome == "Unverifiable":
        envelope_status = "inconclusive"
    elif mid2_status == "Unverifiable":
        envelope_status = "unverifiable"
    else:
        envelope_status = "unavailable"

    limitations: list[str] = []
    if envelope_status == "inconclusive":
        limitations.append(
            "PDF verification is inconclusive or could not fully re-read required inputs; "
            "reference-store agreement alone is not treated as full verification."
        )
    if mode == "limited_independence":
        limitations.append(
            "verification_mode=limited_independence — reference evidence is not fully separate "
            "from the generation filing family for this claim."
        )
    if evidence_coverage == "missing_pdf_evidence":
        limitations.append(
            "PDF evidence_basis is none — no independent PDF figure was established for this claim."
        )
    if not pdf_present:
        limitations.append(
            "Nested pdf_verification block missing on this Mid-2 row; PDF outcome was not checked "
            "in the dossier adapter."
        )

    display_label = CLAIM_VERIFICATION_DISPLAY.get(
        envelope_status, envelope_status
    )
    # When reference agrees but PDF is inconclusive, surface "partially verified" as nuance.
    if envelope_status == "inconclusive" and agreement_status == "supported":
        display_label = "Partially verified — PDF verification inconclusive"

    return {
        "envelope_status": envelope_status,
        "display_label": display_label,
        "agreement_status": agreement_status,
        "mid2_status": mid2_status,
        "reference_store_status": ref_status,
        "pdf_outcome": pdf_outcome,
        "pdf_outcome_status": pdf_outcome_status,
        "pdf_method": pdf_method,
        "pdf_independence": pdf_independence,
        "evidence_basis": evidence_basis,
        "evidence_coverage": evidence_coverage,
        "verification_mode": mode,
        "pdf_explanation": pdf_explanation or None,
        "limitations": limitations,
        "fully_verified": envelope_status == "supported",
    }


def _summary_trust(verification: dict[str, Any] | None) -> dict[str, Any]:
    if not verification:
        return {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unverifiable": 0,
            "temporal_flags": 0,
            "claim_support_rate": None,
        }
    summary = verification.get("summary") or {}
    results = verification.get("results") or []
    total = int(summary.get("total_claims") or len(results) or 0)
    supported = int(summary.get("supported") or 0)
    rate = round(100.0 * supported / total, 1) if total else None
    out = {
        "total_claims": total,
        "supported": supported,
        "contradicted": int(summary.get("contradicted") or 0),
        "unverifiable": int(summary.get("unverifiable") or 0),
        "temporal_flags": int(summary.get("temporal_flags") or 0),
        "claim_support_rate": rate,
    }
    # Preserve Mid-2 coverage diagnostics when present (do not invent).
    for key in (
        "independent_pdf_supported",
        "independent_pdf_contradicted",
        "mixed_evidence_contradicted",
        "limited_independence_supported",
        "unverifiable_claims",
        "input_contradicted_unverifiable",
        "extraction_errors_detected",
    ):
        if key in summary:
            out[key] = summary[key]
    return out


def _assert_bundle_identity(
    *,
    ticker: str,
    period: str,
    cleaned: dict[str, Any],
    claims_doc: dict[str, Any],
    metrics: dict[str, Any],
) -> None:
    """Refuse silent cross-company / cross-period mixing."""
    candidates = []
    for doc in (cleaned, claims_doc, metrics):
        for key in ("entity", "ticker", "company_id", "company"):
            val = doc.get(key)
            if isinstance(val, str) and val.strip():
                candidates.append(val.strip().upper())
                break
    if candidates and any(c != ticker for c in candidates):
        raise ValueError(
            f"Mid-2 artefact entity mismatch for requested {ticker}: saw {candidates}"
        )
    period_hints = []
    for doc in (claims_doc, metrics):
        for key in ("period", "current_period", "reporting_period"):
            val = doc.get(key)
            if isinstance(val, str) and val.strip().upper().startswith("FY"):
                period_hints.append(val.strip().upper())
    # Soft check: if a primary period is declared and disagrees, fail loudly.
    if period_hints and all(p != period for p in period_hints):
        # metrics.current_period often matches; if every hint disagrees, reject.
        raise ValueError(
            f"Mid-2 artefact period mismatch for {ticker}: requested {period}, saw {period_hints}"
        )


def load_mid2_trust_bundle(company_id: str, period: str | None = None) -> dict[str, Any]:
    """Load Mid-2 trust JSON/text artefacts for a company-year."""
    ticker = _norm_ticker(company_id)
    period_id = _norm_period(
        period,
        default=default_trust_period(ticker) or DEFAULT_SYS_PERIOD,
    )
    if not mid2_artefacts_available_for(ticker, period_id):
        missing = missing_artefacts_for(ticker, period_id)
        raise FileNotFoundError(
            f"Mid-2 trust artefacts missing for {ticker} {period_id}: " + ", ".join(missing)
        )
    paths = resolve_mid2_artefact_paths(ticker, period_id)
    metrics = _load_json(paths["metrics"])
    cleaned = _load_json(paths["cleaned"])
    claims_doc = _load_json(paths["claims"])
    generation = _load_json(paths["verification"])
    independent = (
        _load_json(paths["independent_verification"])
        if paths["independent_verification"].is_file()
        else None
    )
    reference = _load_json(paths["reference"]) if paths["reference"].is_file() else None
    report_text = paths["report"].read_text(encoding="utf-8") if paths["report"].is_file() else ""
    _assert_bundle_identity(
        ticker=ticker,
        period=period_id,
        cleaned=cleaned,
        claims_doc=claims_doc,
        metrics=metrics,
    )
    return {
        "ticker": ticker,
        "period": period_id,
        "metrics": metrics,
        "cleaned": cleaned,
        "claims_doc": claims_doc,
        "generation": generation,
        "independent": independent,
        "reference": reference,
        "report_text": report_text,
        "legacy_sys_gold": is_legacy_sys_gold(ticker, period_id),
        "paths": {key: _rel(path) for key, path in paths.items()},
    }


def load_mid2_sys_bundle() -> dict[str, Any]:
    """Backward-compatible SYS FY2025 gold loader."""
    return load_mid2_trust_bundle("SYS", DEFAULT_SYS_PERIOD)


def cleaned_currency(bundle: dict[str, Any]) -> str:
    cleaned = bundle.get("cleaned") or {}
    metrics = bundle.get("metrics") or {}
    return metrics.get("currency") or cleaned.get("currency") or "PKR"


def adapt_mid2_trust(
    *,
    company_id: str,
    period: str | None = None,
    analysis_run_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Convert Mid-2 trust artefacts into validated FindingEnvelopes.

    Mapping summary (unchanged from Milestone 1 SYS adapter):
    - independent verification summary → financial_trust_summary
    - generation verification summary → financial_trust_summary
    - each primary verification result → claim_verification
    - headline / metrics_by_period → financial_metric
    - failed temporal_check rows → temporal_consistency
    - reference cross_source_differences → restatement_difference
    """
    company = require_company(company_id)
    ticker = company.company_id
    period_id = _norm_period(
        period,
        default=default_trust_period(ticker) or DEFAULT_SYS_PERIOD,
    )
    if not mid2_artefacts_available_for(ticker, period_id):
        raise FileNotFoundError(
            f"Mid-2 trust artefacts missing for {ticker} {period_id}: "
            + ", ".join(missing_artefacts_for(ticker, period_id))
        )

    bundle = load_mid2_trust_bundle(ticker, period_id)
    metrics = bundle["metrics"]
    independent = bundle["independent"]
    generation = bundle["generation"]
    reference = bundle["reference"]
    stamp = created_at or _now_iso()
    run_id = analysis_run_id or f"mid2-trust::{ticker}::{period_id}::{stamp}"

    findings: list[FindingEnvelope] = []
    ind_summary = _summary_trust(independent)
    gen_summary = _summary_trust(generation)
    basis = (
        metrics.get("basis")
        or (bundle.get("cleaned") or {}).get("basis")
        or company.default_basis
        or "unknown"
    )
    common_limitations = [
        "Not interchangeable with Enterprise fraud risk.",
        "Not the legacy POC weighted trust score.",
        "Values are adapted from Mid-2 artefacts; the kernel does not recompute verification.",
        f"Reporting basis for this bundle is recorded as {basis!r}; "
        "standalone and consolidated figures must not be treated as interchangeable.",
    ]

    if independent is not None and ind_summary["claim_support_rate"] is not None:
        pdf_ok = ind_summary.get("independent_pdf_supported")
        lim_ok = ind_summary.get("limited_independence_supported")
        coverage_note = ""
        if pdf_ok is not None or lim_ok is not None:
            coverage_note = (
                f" Mid-2 coverage diagnostics: independent_pdf_supported={pdf_ok}, "
                f"limited_independence_supported={lim_ok} "
                "(coverage ≠ full PDF verification of every claim)."
            )
        findings.append(
            validate_finding(
                FindingEnvelope(
                    finding_id=f"{run_id}::trust::independent",
                    finding_type="financial_trust_summary",
                    source_module="mid2_trust",
                    company_id=company.company_id,
                    company_name=company.display_name,
                    reporting_period=period_id,
                    title="Independent / reference claim support rate",
                    description=(
                        f"Mid-2 reference verification for {ticker} {period_id}: "
                        f"{ind_summary['supported']}/{ind_summary['total_claims']} claims Supported "
                        f"({ind_summary['claim_support_rate']}%) by Mid-2's aggregate status field. "
                        "This is claim support against cited evidence / PDF re-read rules, "
                        "not fraud risk and not publisher certification of accounting."
                        + coverage_note
                        + " Per-claim dossier status separates PDF outcome from reference agreement."
                    ),
                    status="informational",
                    observed_value=ind_summary["claim_support_rate"],
                    unit="percent",
                    methodology=(
                        "claim_support_rate = supported / total_claims × 100 "
                        f"from {bundle['paths'].get('independent_verification')}"
                    ),
                    limitations=common_limitations
                    + [
                        "Some claims may use limited_independence verification_mode.",
                        "Coverage fields (e.g. independent_pdf_supported) measure check coverage, "
                        "not automatic agreement with every publisher source.",
                        "Aggregate Mid-2 Supported counts may include claims whose PDF check "
                        "was inconclusive; see per-claim verification honesty fields.",
                    ],
                    evidence_references=[
                        EvidenceReference(
                            evidence_id=f"{ticker}_{period_id}_independent_verification",
                            kind="verification_summary",
                            source=bundle["paths"].get("independent_verification"),
                            period=period_id,
                            value_basis=basis if isinstance(basis, str) else None,
                        )
                    ],
                    created_at=stamp,
                    analysis_run_id=run_id,
                    score_regime="claim_support_mid2_independent",
                    extras={"summary": ind_summary, "basis": basis},
                )
            )
        )

    if gen_summary["claim_support_rate"] is not None:
        findings.append(
            validate_finding(
                FindingEnvelope(
                    finding_id=f"{run_id}::trust::generation",
                    finding_type="financial_trust_summary",
                    source_module="mid2_trust",
                    company_id=company.company_id,
                    company_name=company.display_name,
                    reporting_period=period_id,
                    title="Generation closed-loop claim support rate",
                    description=(
                        f"Generation closed-loop verification for {ticker} {period_id}: "
                        f"{gen_summary['supported']}/{gen_summary['total_claims']} claims Supported "
                        f"({gen_summary['claim_support_rate']}%). "
                        "Shown separately from reference / independent verification."
                    ),
                    status="informational",
                    observed_value=gen_summary["claim_support_rate"],
                    unit="percent",
                    methodology=(
                        "claim_support_rate = supported / total_claims × 100 "
                        f"from {bundle['paths'].get('verification')}"
                    ),
                    limitations=common_limitations
                    + ["Closed-loop agreement is not a fully independent audit."],
                    evidence_references=[
                        EvidenceReference(
                            evidence_id=f"{ticker}_{period_id}_verification",
                            kind="verification_summary",
                            source=bundle["paths"].get("verification"),
                            period=period_id,
                            value_basis=basis if isinstance(basis, str) else None,
                        )
                    ],
                    created_at=stamp,
                    analysis_run_id=run_id,
                    score_regime="claim_support_mid2_generation",
                    extras={"summary": gen_summary, "basis": basis},
                )
            )
        )

    primary = independent if independent is not None else generation
    primary_results = (primary or {}).get("results") or []
    honesty_counts: dict[str, int] = {}
    for row in primary_results:
        claim_id = row.get("claim_id") or "UNKNOWN"
        metric_key = row.get("metric_key") or row.get("metric")
        metric_def = resolve_mid2_metric(metric_key if isinstance(metric_key, str) else None)
        temporal = row.get("temporal_check") or {}
        evidence_ids = row.get("evidence_ids") or []
        claim_period = row.get("period") or period_id
        claim_basis = row.get("value_basis") or basis
        honesty = claim_verification_honesty(row if isinstance(row, dict) else {})
        honesty_counts[honesty["envelope_status"]] = (
            honesty_counts.get(honesty["envelope_status"], 0) + 1
        )
        refs = [
            EvidenceReference(
                evidence_id=str(eid),
                kind="claim_evidence",
                source=row.get("source"),
                pdf_page=row.get("pdf_page") if isinstance(row.get("pdf_page"), int) else None,
                period=claim_period,
                value_basis=claim_basis if isinstance(claim_basis, str) else None,
            )
            for eid in evidence_ids
            if eid
        ]
        limitations = list(common_limitations)
        for lim in honesty.get("limitations") or []:
            if lim not in limitations:
                limitations.append(lim)
        if temporal and temporal.get("passed") is False:
            limitations.append("Temporal consistency check did not pass for this claim.")

        findings.append(
            validate_finding(
                FindingEnvelope(
                    finding_id=f"{run_id}::claim::{claim_id}",
                    finding_type="claim_verification",
                    source_module="mid2_trust",
                    company_id=company.company_id,
                    company_name=company.display_name,
                    reporting_period=claim_period,
                    metric_id=metric_def.metric_id if metric_def else None,
                    title=f"Claim {claim_id}: {row.get('metric') or metric_key}",
                    description=str(row.get("reason") or "Mid-2 claim verification result."),
                    status=str(honesty["envelope_status"]),
                    observed_value=row.get("claimed_value")
                    if isinstance(row.get("claimed_value"), (int, float))
                    else None,
                    reference_value=row.get("verified_value")
                    if isinstance(row.get("verified_value"), (int, float))
                    else None,
                    unit=row.get("unit"),
                    evidence_references=refs,
                    methodology=(
                        f"Mid-2 verification_mode={honesty.get('verification_mode') or 'unknown'}; "
                        f"PDF outcome={honesty.get('pdf_outcome') or 'not_checked'}; "
                        "values copied from Mid-2 verification JSON (not recomputed). "
                        "Dossier envelope status separates PDF verification from reference agreement."
                    ),
                    limitations=limitations,
                    created_at=stamp,
                    analysis_run_id=run_id,
                    score_regime="none",
                    extras={
                        "claim_id": claim_id,
                        "metric_key": metric_key,
                        "value_basis": claim_basis,
                        "verification_mode": honesty.get("verification_mode"),
                        "temporal_check": temporal or None,
                        "mid2_status": honesty.get("mid2_status"),
                        "reference_store_status": honesty.get("reference_store_status"),
                        "agreement_status": honesty.get("agreement_status"),
                        "pdf_outcome": honesty.get("pdf_outcome"),
                        "pdf_outcome_status": honesty.get("pdf_outcome_status"),
                        "pdf_method": honesty.get("pdf_method"),
                        "pdf_independence": honesty.get("pdf_independence"),
                        "evidence_basis": honesty.get("evidence_basis"),
                        "evidence_coverage": honesty.get("evidence_coverage"),
                        "display_label": honesty.get("display_label"),
                        "fully_verified": honesty.get("fully_verified"),
                        "pdf_explanation": honesty.get("pdf_explanation"),
                    },
                )
            )
        )

        if temporal and temporal.get("passed") is False:
            findings.append(
                validate_finding(
                    FindingEnvelope(
                        finding_id=f"{run_id}::temporal::{claim_id}",
                        finding_type="temporal_consistency",
                        source_module="mid2_trust",
                        company_id=company.company_id,
                        company_name=company.display_name,
                        reporting_period=claim_period,
                        metric_id=metric_def.metric_id if metric_def else None,
                        title=f"Temporal inconsistency on claim {claim_id}",
                        description=(
                            "Mid-2 temporal_check failed: "
                            + "; ".join(temporal.get("issues") or ["see verification record"])
                        ),
                        status="watch",
                        evidence_references=refs,
                        methodology="Copied from Mid-2 verification temporal_check (not recomputed).",
                        limitations=[
                            "This is claim temporal consistency within Trust analysis, "
                            "not Cause Identification temporal anomaly detection."
                        ],
                        created_at=stamp,
                        analysis_run_id=run_id,
                        extras={"temporal_check": temporal, "claim_id": claim_id},
                    )
                )
            )

    for metric_period, block in (metrics.get("metrics_by_period") or {}).items():
        for metric_name, payload in (block or {}).items():
            if not isinstance(payload, dict):
                continue
            if payload.get("available") is False:
                continue
            value = payload.get("rounded")
            if value is None:
                value = payload.get("value")
            if value is None:
                continue  # missing ≠ 0
            if not isinstance(value, (int, float)):
                continue
            metric_def = resolve_mid2_metric(metric_name)
            input_ids = [i for i in (payload.get("inputs") or []) if i]
            metric_basis = payload.get("value_basis") or basis
            findings.append(
                validate_finding(
                    FindingEnvelope(
                        finding_id=f"{run_id}::metric::{metric_period}::{metric_name}",
                        finding_type="financial_metric",
                        source_module="mid2_trust",
                        company_id=company.company_id,
                        company_name=company.display_name,
                        reporting_period=metric_period,
                        metric_id=metric_def.metric_id if metric_def else None,
                        title=f"{metric_name} ({metric_period})",
                        description=(
                            f"Mid-2 computed metric {metric_name} for {metric_period}. "
                            f"Formula: {payload.get('formula') or 'see Mid-2 metrics JSON'}."
                        ),
                        status="informational",
                        observed_value=float(value),
                        unit=payload.get("unit"),
                        evidence_references=[
                            EvidenceReference(
                                evidence_id=str(eid),
                                kind="metric_input",
                                period=metric_period,
                                value_basis=metric_basis if isinstance(metric_basis, str) else None,
                            )
                            for eid in input_ids
                        ]
                        or [
                            EvidenceReference(
                                evidence_id=f"{company.company_id}-{metric_period}-{metric_name}",
                                kind="computed_metric",
                                source=bundle["paths"]["metrics"],
                                period=metric_period,
                                value_basis=metric_basis if isinstance(metric_basis, str) else None,
                            )
                        ],
                        methodology=(
                            f"Value copied from {bundle['paths']['metrics']} (python_formula). "
                            "Kernel does not recompute."
                        ),
                        limitations=[
                            "DebtToEquity uses TotalLiabilities/TotalEquity (audited Mid-2 definition)."
                            if metric_name == "DebtToEquity"
                            else "Metric definition follows Mid-2 Trust dictionary."
                        ]
                        + [
                            f"Bundle reporting basis={basis!r}; metric value_basis={metric_basis!r}."
                        ],
                        created_at=stamp,
                        analysis_run_id=run_id,
                        extras={
                            "mid2_metric_key": metric_name,
                            "formula": payload.get("formula"),
                            "value_basis": metric_basis,
                            "source_document": payload.get("source_document"),
                        },
                    )
                )
            )

    if reference:
        for diff in reference.get("cross_source_differences_vs_generation") or []:
            if not isinstance(diff, dict):
                continue
            metric_name = diff.get("metric")
            diff_period = diff.get("period") or period_id
            metric_def = resolve_mid2_metric(metric_name if isinstance(metric_name, str) else None)
            findings.append(
                validate_finding(
                    FindingEnvelope(
                        finding_id=(
                            f"{run_id}::restatement::{diff_period}::{metric_name or 'metric'}"
                        ),
                        finding_type="restatement_difference",
                        source_module="mid2_trust",
                        company_id=company.company_id,
                        company_name=company.display_name,
                        reporting_period=diff_period,
                        metric_id=metric_def.metric_id if metric_def else None,
                        title=f"Restatement difference: {metric_name} ({diff_period})",
                        description=(
                            f"Original vs restated/working difference recorded in independent "
                            f"reference store (status={diff.get('status')})."
                        ),
                        status="informational",
                        observed_value=diff.get("generation_value")
                        if isinstance(diff.get("generation_value"), (int, float))
                        else None,
                        reference_value=diff.get("reference_value")
                        if isinstance(diff.get("reference_value"), (int, float))
                        else None,
                        methodology=(
                            f"Copied from {bundle['paths'].get('reference')} "
                            "cross_source_differences."
                        ),
                        limitations=[
                            "Does not assert fraud; documents restatement provenance only."
                        ],
                        evidence_references=[
                            EvidenceReference(
                                evidence_id=f"{ticker}_{period_id}_independent_reference",
                                kind="reference_difference",
                                source=bundle["paths"].get("reference"),
                                period=diff_period,
                            )
                        ],
                        created_at=stamp,
                        analysis_run_id=run_id,
                        extras={"delta": diff.get("delta"), "independence": diff.get("independence")},
                    )
                )
            )

    headline_key = f"headline_{period_id.lower()}" if period_id else "headline_fy2025"
    headline = metrics.get(headline_key) or metrics.get("headline_fy2025") or {}

    return {
        "company": company.to_dict(),
        "reporting_period": period_id,
        "analysis_run_id": run_id,
        "created_at": stamp,
        "source_module": "mid2_trust",
        "provenance": {
            "adapter": "platform_kernel.adapters.mid2_sys_trust.adapt_mid2_trust",
            "artefacts": bundle["paths"],
            "legacy_sys_gold": bundle.get("legacy_sys_gold", False),
            "independent_verification_available": independent is not None,
            "note": (
                "Findings are adapted from Mid-2 artefacts; ratios and verifications "
                "are not recomputed by the kernel."
            ),
        },
        "summaries": {
            "independent": ind_summary,
            "generation": gen_summary,
            "headline": headline,
            "headline_fy2025": metrics.get("headline_fy2025") or headline,
            "currency": metrics.get("currency") or cleaned_currency(bundle),
            "basis": basis,
            "comparison": metrics.get("comparison") or f"{period_id} vs prior year",
            "available_periods": list_available_trust_periods(ticker),
            # Adapter-derived honesty counts (not Mid-2 rates; do not replace claim_support_rate).
            "verification_honesty_counts": dict(sorted(honesty_counts.items())),
        },
        "findings": [f.to_dict() for f in findings],
        "report_excerpt": (bundle["report_text"] or "")[:2000],
    }


def adapt_mid2_sys_trust(
    *,
    company_id: str = "SYS",
    analysis_run_id: str | None = None,
    created_at: str | None = None,
    period: str | None = None,
) -> dict[str, Any]:
    """SYS-oriented wrapper (Milestone 1 API).

    For ``company_id='SYS'`` defaults to FY2025 legacy gold.
    Other company_ids are accepted and delegated to ``adapt_mid2_trust``.
    """
    ticker = _norm_ticker(company_id)
    period_id = period or (DEFAULT_SYS_PERIOD if ticker == "SYS" else default_trust_period(ticker))
    return adapt_mid2_trust(
        company_id=ticker,
        period=period_id,
        analysis_run_id=analysis_run_id,
        created_at=created_at,
    )


def company_identity_for_sys() -> CompanyIdentity:
    return require_company("SYS")
