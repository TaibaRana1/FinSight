"""Verification-driven report refinement loop.

Never silently edits contradicted numbers to force a pass. Feedback is returned
to report generation; originals are preserved alongside refined outputs.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from independent import verify_against_independent_reference
from logical import apply_logical_flags, check_logical_consistency
from pdf_verify import apply_pdf_verification, save_pdf_verification, verify_claims_against_pdf
from run_context import get_context
from verify import load_json, verify_claims_document


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _feedback_from_verification(document: dict[str, Any]) -> list[dict[str, Any]]:
    feedback = []
    for row in document.get("results") or []:
        if row.get("status") in {"Contradicted", "Unverifiable"}:
            # Skip pure qualitative pending items without metric for refinement targeting
            if row.get("claimed_value") is None and not row.get("metric_key"):
                continue
            feedback.append(
                {
                    "claim_id": row.get("claim_id"),
                    "metric": row.get("metric"),
                    "metric_key": row.get("metric_key"),
                    "status": row.get("status"),
                    "reason": row.get("reason"),
                    "evidence_ids": row.get("evidence_ids") or [],
                    "period": row.get("period"),
                }
            )
    return feedback


def run_refinement_loop(
    *,
    cleaned: dict[str, Any],
    metrics: dict[str, Any],
    max_retries: int = 2,
    use_llm: bool = False,
    use_independent: bool = True,
) -> dict[str, Any]:
    """Generate → extract → verify → feedback → regenerate (bounded)."""
    import sys

    root = project_root()
    rg = root / "report_generation"
    ce = root / "claim_extraction"
    for path in (str(rg), str(ce), str(root / "initial_verification")):
        if path not in sys.path:
            sys.path.insert(0, path)

    from extract import build_claims_document  # noqa: WPS433
    from writer import generate_report_bundle, save_report_bundle  # noqa: WPS433

    history: list[dict[str, Any]] = []
    last_pdf_doc: dict[str, Any] | None = None
    feedback: list[dict[str, Any]] | None = None
    final_bundle = None
    final_claims = None
    final_verification = None

    ctx = get_context()
    out_dir = ctx.refined_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    for attempt in range(max_retries + 1):
        bundle = generate_report_bundle(
            cleaned,
            metrics,
            use_llm=use_llm,
            verification_feedback=feedback,
        )
        # Preserve each attempt
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        txt_path = out_dir / f"{ctx.stem}_report_attempt{attempt}_{stamp}.txt"
        json_path = out_dir / f"{ctx.stem}_report_attempt{attempt}_{stamp}.json"
        save_report_bundle(bundle, txt_path=txt_path, json_path=json_path)

        claims_doc = build_claims_document(
            bundle["report_text"],
            report_path=txt_path,
            include_uncited=False,
            include_qualitative=True,
            use_llm_assist=False,
        )
        # Numerical-only subset for scoring primary verification
        numeric_doc = {
            **claims_doc,
            "claims": [c for c in claims_doc["claims"] if c.get("claimed_value") is not None],
        }

        # Generation-store verification (closed-loop capable; used for UI regression continuity)
        generation_verification = verify_claims_document(numeric_doc, cleaned, metrics)
        logical_issues = check_logical_consistency(
            generation_verification.get("results") or [], cleaned=cleaned
        )
        generation_verification = apply_logical_flags(generation_verification, logical_issues)

        independent_verification = None
        if use_independent:
            try:
                independent_verification = verify_against_independent_reference(
                    numeric_doc,
                    generation_cleaned=cleaned,
                    generation_metrics=metrics,
                )
                independent_verification = apply_logical_flags(
                    independent_verification,
                    check_logical_consistency(
                        independent_verification.get("results") or [], cleaned=cleaned
                    ),
                )
            except FileNotFoundError:
                independent_verification = {
                    "ok": False,
                    "warning": "Independent reference missing; skipped.",
                }
            # Independent re-read of every claim from the original PDF. Contradictions found
            # here are not "refined away": the writer reads Stage B, so regenerating cannot fix
            # an extraction error; they stay Contradicted in the final verification.
            pdf_doc = verify_claims_against_pdf(numeric_doc, cleaned)
            last_pdf_doc = pdf_doc
            if isinstance(independent_verification, dict) and \
                    independent_verification.get("results") is not None:
                independent_verification = apply_pdf_verification(independent_verification, pdf_doc)

        # Refinement feedback prefers independent contradictions when available;
        # otherwise uses generation-store failures.
        verification = (
            independent_verification
            if isinstance(independent_verification, dict)
            and independent_verification.get("results") is not None
            else generation_verification
        )
        verification["generation_store_verification_summary"] = generation_verification.get("summary")

        # Also verify qualitative as Unverifiable placeholders
        qualitative_results = []
        for claim in claims_doc["claims"]:
            if claim.get("claimed_value") is not None:
                continue
            qualitative_results.append(
                {
                    "claim_id": claim.get("claim_id"),
                    "metric": claim.get("metric"),
                    "metric_key": claim.get("metric_key"),
                    "claimed_value": None,
                    "verified_value": None,
                    "unit": claim.get("unit"),
                    "period": claim.get("period"),
                    "status": "Unverifiable",
                    "reason": "Qualitative/analytical claim has no numeric evidence linkage in Mid-2 store.",
                    "evidence_ids": [],
                    "claim_category": claim.get("claim_category"),
                    "temporal_check": {"passed": False, "issues": ["qualitative"]},
                }
            )

        attempt_record = {
            "attempt": attempt,
            "txt_path": str(txt_path),
            "json_path": str(json_path),
            "generation_mode": bundle.get("generation_mode"),
            "summary": verification.get("summary"),
            "feedback_in": feedback,
            "logical_issues": logical_issues,
            "qualitative_unverifiable": len(qualitative_results),
        }
        history.append(attempt_record)

        final_bundle = bundle
        final_claims = claims_doc
        final_verification = verification
        final_verification["qualitative_results"] = qualitative_results

        # Drive refinement from actionable failures. Restatement cross-source diffs that are
        # expected (documented in reference) should not infinite-loop regeneration.
        feedback = _feedback_from_verification(generation_verification)
        if generation_verification["summary"].get("contradicted", 0) == 0:
            # Still attach independent cross-source notes once, then stop.
            if isinstance(independent_verification, dict):
                cross = (independent_verification.get("verification_regime") or {}).get(
                    "cross_source_differences"
                ) or []
                if cross and attempt == 0:
                    feedback = list(feedback) + [
                        {
                            "claim_id": None,
                            "metric": diff.get("metric"),
                            "metric_key": diff.get("metric"),
                            "status": "Unverifiable",
                            "reason": (
                                f"Cross-source restatement difference for {diff.get('period')} "
                                f"{diff.get('metric')}: generation={diff.get('generation_value')} "
                                f"reference={diff.get('reference_value')}."
                            ),
                            "evidence_ids": [],
                            "period": diff.get("period"),
                        }
                        for diff in cross[:5]
                    ]
                    # one more pass to surface limitations, then exit next iteration
                    if max_retries == 0:
                        break
                    # continue once with feedback, then stop after next attempt
                else:
                    break
            else:
                break

        # Persist both verification regimes each attempt
        attempt_record["generation_summary"] = generation_verification.get("summary")
        attempt_record["independent_summary"] = (
            independent_verification.get("summary")
            if isinstance(independent_verification, dict)
            else None
        )

    # Persist primary refined outputs (also refresh main generated paths on last success)
    assert final_bundle is not None and final_claims is not None and final_verification is not None
    main_txt = ctx.report_txt_path
    main_json = ctx.report_json_path
    save_report_bundle(final_bundle, txt_path=main_txt, json_path=main_json)

    claims_path = ctx.claims_path
    claims_path.parent.mkdir(parents=True, exist_ok=True)
    claims_path.write_text(json.dumps(final_claims, indent=2) + "\n", encoding="utf-8")

    # UI-compatible file stays generation-store verification (stable Mid-2 demo contract)
    generation_final = verify_claims_document(
        {
            **final_claims,
            "claims": [c for c in final_claims["claims"] if c.get("claimed_value") is not None],
        },
        cleaned,
        metrics,
    )
    generation_final = apply_logical_flags(
        generation_final,
        check_logical_consistency(generation_final.get("results") or [], cleaned=cleaned),
    )
    verification_path = ctx.verification_path
    verification_path.parent.mkdir(parents=True, exist_ok=True)
    verification_path.write_text(json.dumps(generation_final, indent=2) + "\n", encoding="utf-8")

    independent_path = ctx.independent_verification_path
    independent_path.write_text(json.dumps(final_verification, indent=2) + "\n", encoding="utf-8")
    if last_pdf_doc is not None:
        save_pdf_verification(last_pdf_doc, ctx.pdf_verification_path)

    refinement_path = ctx.refinement_path
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "max_retries": max_retries,
        "attempts": history,
        "final_summary": final_verification.get("summary"),
        "pdf_verification_summary": (last_pdf_doc or {}).get("summary"),
        "final_feedback_remaining": feedback,
        "paths": {
            "report_txt": str(main_txt),
            "report_json": str(main_json),
            "claims": str(claims_path),
            "verification": str(verification_path),
        },
        "note": (
            "Refinement sends verification feedback into report generation limitations/risk "
            "sections. It does not rewrite contradicted source numbers."
        ),
    }
    refinement_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    payload["_output_path"] = str(refinement_path)
    payload["bundle"] = final_bundle
    payload["claims"] = final_claims
    payload["verification"] = final_verification
    return payload
