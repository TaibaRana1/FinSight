"""End-to-end Mid-2 pipeline orchestration.

PDFs/sources → ingestion → data processing → report generation →
claim extraction → verification (+ optional refinement).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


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


def run_pipeline(
    *,
    skip_pdf_ingest: bool = False,
    pdf_limit: int | None = 2,
    use_llm: bool = False,
    refine: bool = True,
    max_retries: int = 1,
) -> dict:
    _ensure_paths()

    from clean import run_clean
    from metrics import run_metrics
    from validate import run_validate
    from data_ingestion.multi_source import load_all_sources, merge_draft_with_curated
    from data_ingestion.pdf_statements import save_json
    from data_ingestion.reference_store import build_independent_reference
    from refine import run_refinement_loop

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
    curated_path = ROOT / "data" / "raw" / "SYS" / "SYS_annual.json"
    curated = json.loads(curated_path.read_text(encoding="utf-8"))
    if bundle.draft_raw is not None:
        merged = merge_draft_with_curated(curated, bundle.draft_raw)
        save_json(merged, ROOT / "data" / "ingestion" / "SYS_curated_with_pdf_review.json")
    ref = build_independent_reference()
    print(f"  reference -> {ref['_output_path']}")

    print("\n[2/6] Data processing (clean → validate → metrics)")
    cleaned = run_clean()
    report = run_validate()
    if not report["passed"]:
        raise RuntimeError(f"Validation failed with {report['error_count']} errors")
    metrics = run_metrics()
    print(f"  headline FY2025: {metrics['headline_fy2025']}")

    print("\n[3-6/6] Report generation → claims → verification" + (" → refine" if refine else ""))
    cleaned_data = json.loads((ROOT / "data" / "clean" / "SYS_cleaned.json").read_text(encoding="utf-8"))
    metrics_data = json.loads((ROOT / "data" / "metrics" / "SYS_metrics.json").read_text(encoding="utf-8"))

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
        gen_out = ROOT / "data" / "verification" / "SYS_FY2025_verification.json"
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
        indep_out = ROOT / "data" / "verification" / "SYS_FY2025_independent_verification.json"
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
        "ingestion_counts": bundle.to_dict()["counts"],
        "validation_passed": report["passed"],
        "headline_fy2025": metrics["headline_fy2025"],
        "verification_summary": summary,
    }
    summary_path = ROOT / "data" / "metrics" / "SYS_mid2_pipeline_summary.json"
    save_json(
        {
            "ingestion_counts": bundle.to_dict()["counts"],
            "validation_passed": report["passed"],
            "headline_fy2025": metrics["headline_fy2025"],
            "verification_summary": summary,
        },
        summary_path,
    )
    print(f"\nSummary -> {summary_path}")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FinSight Mid-2 pipeline")
    parser.add_argument("--skip-pdf-ingest", action="store_true")
    parser.add_argument("--pdf-limit", type=int, default=2)
    parser.add_argument("--use-llm", action="store_true")
    parser.add_argument("--no-refine", action="store_true")
    parser.add_argument("--max-retries", type=int, default=1)
    args = parser.parse_args(argv)
    try:
        run_pipeline(
            skip_pdf_ingest=args.skip_pdf_ingest,
            pdf_limit=args.pdf_limit,
            use_llm=args.use_llm,
            refine=not args.no_refine,
            max_retries=args.max_retries,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"PIPELINE FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
