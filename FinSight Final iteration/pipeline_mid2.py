"""End-to-end Mid-2 pipeline orchestration.

PDFs/sources -> ingestion -> data processing -> report generation ->
claim extraction -> verification (+ optional refinement).

    python pipeline_mid2.py --skip-pdf-ingest                 # SYS FY2025 reference run
    python pipeline_mid2.py --company NML --period FY2025     # any eligible company-year

The SYS FY2025 run reads the curated data/raw/SYS/SYS_annual.json and writes the legacy
SYS_* files. Every other run is built from Stage B corrected observations
(data_ingestion/stage_b_loader.py). It is allowed only for company-years that the
eligibility registry marks as Tier 1-3, and it writes only under
data/companies/<TICKER>/<PERIOD>/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class IneligibleCompanyError(ValueError):
    """The requested company-year is not supported (Tier 4 or unknown)."""


def _ensure_paths() -> None:
    for path in (
        ROOT,
        ROOT / "data_processing",
        ROOT / "data_ingestion",
        ROOT / "report_generation",
        ROOT / "claim_extraction",
        ROOT / "initial_verification",
    ):
        text = str(path)
        if text not in sys.path:
            sys.path.insert(0, text)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_context(company: str | None, period: str | None):
    """RunContext for a request; SYS FY2025 (or no company) is the legacy reference run."""
    _ensure_paths()
    from run_context import SYS_CONTEXT, company_context
    from data_ingestion.stage_b_loader import load_registry

    ticker = (company or "SYS").strip().upper()
    period = (period or ("FY2025" if ticker == "SYS" else "")).strip().upper()
    if ticker == "SYS" and period == "FY2025":
        return SYS_CONTEXT, None
    if not period:
        raise IneligibleCompanyError(f"A reporting period is required for {ticker}")
    registry = load_registry()
    entry = next(
        (e for e in registry.get("entries") or []
         if e.get("ticker") == ticker and e.get("period") == period),
        None,
    )
    if entry is None:
        raise IneligibleCompanyError(f"{ticker} {period} is not in the eligibility registry")
    if not entry.get("eligible"):
        raise IneligibleCompanyError(
            f"{ticker} {period} is Tier {entry.get('tier')} (unsupported): "
            + "; ".join(entry.get("reasons") or [])
        )
    ctx = company_context(
        ticker,
        period,
        name=entry.get("name") or ticker,
        prior_period=entry.get("prior_period"),
        basis=entry.get("basis") or "consolidated",
        tier=entry.get("tier"),
    )
    return ctx, entry


def run_pipeline(
    *,
    skip_pdf_ingest: bool = False,
    pdf_limit: int | None = 2,
    use_llm: bool = False,
    refine: bool = True,
    max_retries: int = 1,
    company: str | None = None,
    period: str | None = None,
) -> dict:
    _ensure_paths()
    from run_context import using_context

    ctx, entry = resolve_context(company, period)
    with using_context(ctx):
        if ctx.legacy_sys:
            return _run_pipeline_active(
                skip_pdf_ingest=skip_pdf_ingest,
                pdf_limit=pdf_limit,
                use_llm=use_llm,
                refine=refine,
                max_retries=max_retries,
            )
        return _run_company_pipeline(
            ctx, entry, use_llm=use_llm, refine=refine, max_retries=max_retries
        )


def _run_company_pipeline(ctx, entry: dict, *, use_llm: bool, refine: bool,
                          max_retries: int) -> dict:
    """Stage B company-year run. Same modules as SYS; inputs/outputs isolated per run."""
    from data_ingestion.pdf_statements import save_json
    from data_ingestion import stage_b_loader as loader

    print(f"=== FinSight Mid-2 Pipeline: {ctx.ticker} {ctx.cur} (Tier {ctx.tier}) ===")
    print("\n[1/6] Stage B curated input + reference store")
    built = loader.build_company_year(ctx.ticker, ctx.cur)
    raw = built["raw"]
    if raw.get("entity") != ctx.ticker:
        raise RuntimeError(f"Loader returned {raw.get('entity')} for {ctx.ticker}")
    ctx.company_dir.mkdir(parents=True, exist_ok=True)
    save_json(raw, ctx.raw_path)
    print(f"  curated -> {ctx.raw_path}")
    return _run_pipeline_active(
        skip_pdf_ingest=True,
        pdf_limit=None,
        use_llm=use_llm,
        refine=refine,
        max_retries=max_retries,
        company_entry=entry,
        loader_diagnostics=built["diagnostics"],
    )


def _write_manifest(ctx, entry: dict, diagnostics: dict, summary: dict) -> None:
    from data_ingestion import stage_b_loader as loader
    from data_ingestion.pdf_statements import save_json

    raw = json.loads(ctx.raw_path.read_text(encoding="utf-8"))
    observation_ids = sorted({
        f.get("observation_id")
        for block in (raw.get("periods") or {}).values()
        for f in (block.get("fields") or {}).values()
        if f.get("observation_id")
    })
    outputs = {}
    for name in ("raw_path", "clean_path", "validation_path", "metrics_path", "reference_path",
                 "report_txt_path", "report_json_path", "claims_path", "verification_path",
                 "independent_verification_path", "pdf_verification_path", "refinement_path",
                 "summary_path"):
        path = getattr(ctx, name)
        if path.exists():
            outputs[name] = {"path": str(path.relative_to(ROOT)).replace("\\", "/"),
                             "sha256": _sha256(path)}
    save_json(
        {
            "ticker": ctx.ticker,
            "period": ctx.cur,
            "prior_period": ctx.prev,
            "report_type": "company_report",
            "basis": ctx.basis,
            "tier": ctx.tier,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_source": "stage_b_corrected_observations",
            "stage_b_csv": str(loader.STAGE_B_CSV.relative_to(loader.REPO_ROOT)).replace("\\", "/"),
            "stage_b_sha256": loader.stage_b_sha256(),
            "observation_ids": observation_ids,
            "excluded_rows": diagnostics.get("excluded_rows"),
            "loader_notes": diagnostics.get("notes"),
            "registry_entry": {k: v for k, v in (entry or {}).items()
                               if k != "evidence_observations"},
            "verification_summary": summary,
            "outputs": outputs,
        },
        ctx.manifest_path,
    )


def _run_pipeline_active(
    *,
    skip_pdf_ingest: bool = False,
    pdf_limit: int | None = 2,
    use_llm: bool = False,
    refine: bool = True,
    max_retries: int = 1,
    company_entry: dict | None = None,
    loader_diagnostics: dict | None = None,
) -> dict:
    """Run the pipeline for the active RunContext."""
    from run_context import get_context

    ctx = get_context()

    from clean import run_clean
    from metrics import run_metrics
    from validate import run_validate
    from data_ingestion.multi_source import load_all_sources, merge_draft_with_curated
    from data_ingestion.pdf_statements import save_json
    from data_ingestion.reference_store import build_independent_reference
    from refine import run_refinement_loop

    if ctx.legacy_sys:
        print("=== FinSight Mid-2 End-to-End Pipeline ===")

        print("\n[1/6] Multi-source ingestion + reference store")
        bundle = load_all_sources(
            ingest_pdfs=not skip_pdf_ingest,
            pdf_limit=pdf_limit,
            save=True,
        )
        print(
            f"  PDFs statements={len(bundle.statements)} other={len(bundle.quarterly)} "
            f"news={len(bundle.news)} market={len(bundle.market)}"
        )
        curated_path = ctx.raw_path
        curated = json.loads(curated_path.read_text(encoding="utf-8"))
        if bundle.draft_raw is not None:
            merged = merge_draft_with_curated(curated, bundle.draft_raw)
            save_json(merged, ROOT / "data" / "ingestion" / "SYS_curated_with_pdf_review.json")
        ingestion_counts = bundle.to_dict()["counts"]
    else:
        # Stage B runs have no multi-source PDF ingestion step: the curated input was
        # built from corrected observations, whose PDF pages were checked when the
        # eligibility registry was built.
        ingestion_counts = {"stage_b_observations": len(
            {f.get("observation_id")
             for block in (json.loads(ctx.raw_path.read_text(encoding="utf-8")).get("periods") or {}).values()
             for f in (block.get("fields") or {}).values() if f.get("observation_id")})}
    if ctx.legacy_sys:
        # Legacy order (unchanged): the SYS reference reads the previous cleaned/metrics files.
        ref = build_independent_reference()
        print(f"  reference -> {ref['_output_path']}")

    print("\n[2/6] Data processing (clean -> validate -> metrics)")
    cleaned = run_clean()
    report = run_validate()
    if not report["passed"]:
        raise RuntimeError(
            f"Validation failed with {report['error_count']} errors: "
            + "; ".join(e.get("message", "") for e in report["errors"][:5])
        )
    metrics = run_metrics()
    if not ctx.legacy_sys:
        # A new company-year has no earlier cleaned/metrics files: build the reference
        # from this run's own outputs.
        ref = build_independent_reference()
        print(f"  reference -> {ref['_output_path']}")
    print(f"  headline {ctx.cur}: {metrics['headline_fy2025']}")

    print("\n[3-6/6] Report generation -> claims -> verification" + (" -> refine" if refine else ""))
    cleaned_data = json.loads(ctx.clean_path.read_text(encoding="utf-8"))
    metrics_data = json.loads(ctx.metrics_path.read_text(encoding="utf-8"))

    if refine:
        result = run_refinement_loop(
            cleaned=cleaned_data,
            metrics=metrics_data,
            max_retries=max_retries,
            use_llm=use_llm,
            use_independent=True,
        )
        summary = result["verification"]["summary"]
        print(f"  refinement attempts: {len(result['attempts'])}")
    else:
        from extract import run_extract
        from writer import run_writer
        from verify import run_verification
        from independent import verify_against_independent_reference, load_reference
        from logical import apply_logical_flags, check_logical_consistency

        from verify import verify_claims_document

        writer_bundle = run_writer(use_llm=use_llm)
        claims_doc = run_extract()
        numeric_doc = {
            **claims_doc,
            "claims": [c for c in claims_doc["claims"] if c.get("claimed_value") is not None],
        }
        # Generation-store verification (UI-compatible closed-loop artifact)
        generation_verification = verify_claims_document(
            numeric_doc, cleaned_data, metrics_data
        )
        generation_verification = apply_logical_flags(
            generation_verification,
            check_logical_consistency(
                generation_verification.get("results") or [], cleaned=cleaned_data
            ),
        )
        gen_out = ctx.verification_path
        gen_out.parent.mkdir(parents=True, exist_ok=True)
        gen_out.write_text(
            json.dumps(generation_verification, indent=2) + "\n", encoding="utf-8"
        )
        # Independent-reference verification (separate artifact; never overwrite generation)
        try:
            independent_verification = verify_against_independent_reference(
                numeric_doc,
                reference=load_reference(),
                generation_cleaned=cleaned_data,
                generation_metrics=metrics_data,
            )
            independent_verification = apply_logical_flags(
                independent_verification,
                check_logical_consistency(
                    independent_verification.get("results") or [], cleaned=cleaned_data
                ),
            )
        except FileNotFoundError:
            independent_verification = {
                "ok": False,
                "warning": "Independent reference missing; generation-store verification only.",
                "summary": generation_verification.get("summary"),
            }
        from pdf_verify import (apply_pdf_verification, save_pdf_verification,
                                verify_claims_against_pdf)

        pdf_doc = verify_claims_against_pdf(numeric_doc, cleaned_data)
        save_pdf_verification(pdf_doc, ctx.pdf_verification_path)
        if independent_verification.get("results") is not None:
            independent_verification = apply_pdf_verification(independent_verification, pdf_doc)
        indep_out = ctx.independent_verification_path
        indep_out.write_text(
            json.dumps(independent_verification, indent=2) + "\n", encoding="utf-8"
        )
        summary = independent_verification.get("summary") or generation_verification["summary"]
        result = {
            "bundle": writer_bundle,
            "claims": claims_doc,
            "verification": independent_verification,
            "generation_verification": generation_verification,
            "attempts": [],
        }

    print(
        f"  final: Supported={summary.get('supported')} "
        f"Contradicted={summary.get('contradicted')} "
        f"Unverifiable={summary.get('unverifiable')}"
    )
    result["pipeline_summary"] = {
        "ingestion_counts": ingestion_counts,
        "validation_passed": report["passed"],
        "headline_fy2025": metrics["headline_fy2025"],
        "verification_summary": summary,
    }
    summary_path = ctx.summary_path
    summary_doc = {
        "ingestion_counts": ingestion_counts,
        "validation_passed": report["passed"],
        "headline_fy2025": metrics["headline_fy2025"],
        "verification_summary": summary,
    }
    if not ctx.legacy_sys:
        summary_doc.update({
            "entity": ctx.ticker,
            "period": ctx.cur,
            "prior_period": ctx.prev,
            "validation_warnings": report.get("warning_count"),
        })
    save_json(summary_doc, summary_path)
    if not ctx.legacy_sys:
        _write_manifest(ctx, company_entry or {}, loader_diagnostics or {}, summary)
    print(f"\nSummary -> {summary_path}")
    result["context"] = {"ticker": ctx.ticker, "period": ctx.cur, "prior_period": ctx.prev,
                         "legacy_sys": ctx.legacy_sys}
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FinSight Mid-2 pipeline")
    parser.add_argument("--skip-pdf-ingest", action="store_true")
    parser.add_argument("--pdf-limit", type=int, default=2)
    parser.add_argument("--use-llm", action="store_true")
    parser.add_argument("--no-refine", action="store_true")
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--company", help="ticker, e.g. NML (default: SYS reference run)")
    parser.add_argument("--period", help="reporting year, e.g. FY2025")
    args = parser.parse_args(argv)
    try:
        run_pipeline(
            skip_pdf_ingest=args.skip_pdf_ingest,
            pdf_limit=args.pdf_limit,
            use_llm=args.use_llm,
            refine=not args.no_refine,
            max_retries=args.max_retries,
            company=args.company,
            period=args.period,
        )
    except IneligibleCompanyError as exc:
        print(f"PIPELINE REFUSED: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001 - CLI boundary: report any failure as exit 1
        print(f"PIPELINE FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
