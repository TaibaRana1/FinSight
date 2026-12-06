#!/usr/bin/env python3
"""
Phase 9 — Evidence-grounded financial anomaly explanations.

Reads Phase 6–8 outputs (read-only). Does not recalculate detection scores
or modify Phase 4–8 data / Next.js application.
"""
from __future__ import annotations

import hashlib
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from evidence_explanations.engine import (  # noqa: E402
    run_phase9,
    validate_outputs,
    write_outputs,
)
from evidence_explanations.loaders import (  # noqa: E402
    index_observations_by_id,
    load_phase_inputs,
    read_csv,
    write_csv,
)


OUT = ROOT / "data" / "processed" / "phase9"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def source_integrity_hashes() -> list[dict[str, str]]:
    paths = [
        ROOT / "data" / "processed" / "phase6" / "financial_observations.csv",
        ROOT / "data" / "processed" / "phase6" / "financial_ratios.csv",
        ROOT / "data" / "processed" / "phase7" / "peer_anomaly_results.csv",
        ROOT / "data" / "processed" / "phase8" / "cross_statement_results.csv",
    ]
    rows = []
    for p in paths:
        rows.append(
            {
                "path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "sha256": file_sha256(p),
                "bytes": str(p.stat().st_size),
            }
        )
    return rows


def write_methodology(path: Path) -> None:
    text = f"""# Phase 9 Methodology — Evidence-Grounded Explanations

Generated (UTC): `{utc_now()}`

## Research framing

Module: **Cross-Company Financial Anomaly Intelligence**  
Parent: AI-Powered Trustworthy Financial Intelligence  

Phase 9 explains Phase 7 peer-relative flags and Phase 8 cross-statement flags.  
It does **not** classify fraud and does **not** merge engines into one score.

## Architecture

1. Load Phase 6 observations/ratios and Phase 7/8 result CSVs (read-only).
2. Select findings: Phase 7 `is_anomaly=yes`; Phase 8 potential/detected inconsistency.
3. Assign stable `explanation_id` while preserving original `anomaly_id`.
4. Retrieve Phase 6 evidence by observation ID (fallback: company/year/basis/metric).
5. Relate P7–P8 pairs via shared financial concepts (never by company-year alone).
6. Emit deterministic explanation templates + investigation suggestions.
7. Run synthetic tests separately from real outputs.

Code: `scripts/evidence_explanations/` via `scripts/run_phase9_explanations.py`.

## Input schemas

See `schema_inspection_report.md` in this folder.

## Finding identification

Join keys: `company_id` + `financial_year` + `reporting_basis` (+ metric/rule).  
Never join on company name alone. Never mix reporting bases.

## Evidence retrieval

- Prefer `source_observation_ids` from Phase 7/8.
- Exact source values retained in `financial_value`; display rounding is separate.
- Missing pages/IDs/values are recorded — never fabricated.

## Relationship matching

Concept maps link ratio metrics to cross-statement rules (e.g. OCF/PAT ↔ R1; debt/equity ↔ R4).  
Labels: `related`, `potentially_related`, `not_related`, `insufficient_information`.  
Related findings are **not** independent confirmations.

## Explanation templates

Deterministic peer, cross-statement, and combined templates. No LLM generation of facts.

## Comparability restrictions

Separate / unconsolidated / consolidated never mixed; PKR provenance preserved from sources.

## Reproducibility

Re-run `python scripts/run_phase9_explanations.py`. Compare output hashes across consecutive runs.
"""
    path.write_text(text, encoding="utf-8")


def write_evaluation(
    path: Path,
    *,
    result: dict,
    checks: list[dict[str, str]],
    integrity_before: list[dict[str, str]],
    integrity_after: list[dict[str, str]],
    repro_ok: bool,
) -> None:
    unified = result["unified_findings"]
    evidence = result["finding_evidence"]
    relationships = result["finding_relationships"]
    explanations = result["explanations"]
    synthetic = result["synthetic_test_results"]
    exclusions = result["explanation_exclusions"]

    p7 = [u for u in unified if u["source_phase"] == "phase7"]
    p8 = [u for u in unified if u["source_phase"] == "phase8"]
    complete = [u for u in unified if u["evidence_completeness"] == "complete"]
    partial = [u for u in unified if u["evidence_completeness"] == "partial"]
    insuff = [u for u in unified if u["evidence_completeness"] == "insufficient"]
    related = [r for r in relationships if r["relationship_type"] == "related"]
    pot = [r for r in relationships if r["relationship_type"] == "potentially_related"]
    unrelated = [r for r in relationships if r["relationship_type"] == "not_related"]
    syn_pass = sum(1 for s in synthetic if s["test_result"] == "pass")
    check_pass = sum(1 for c in checks if c["result"] == "pass")

    # Evidence success: findings with at least one evidence row
    with_ev = {e["explanation_id"] for e in evidence}
    ev_rate = (len(with_ev) / len(unified)) if unified else 0.0

    integrity_ok = integrity_before == integrity_after

    lines = [
        "# Phase 9 Evaluation Report",
        "",
        f"Generated (UTC): `{utc_now()}`",
        "",
        "## Processing counts",
        "",
        f"- Phase 7 findings processed: **{len(p7)}** (from {result['meta']['p7_input_rows']} scored cells)",
        f"- Phase 8 findings processed: **{len(p8)}** (from {result['meta']['p8_input_rows']} rule rows)",
        f"- Unified findings: **{len(unified)}**",
        f"- Evidence rows: **{len(evidence)}**",
        f"- Explanations (individual + combined): **{len(explanations)}**",
        f"- Combined related explanations: **{sum(1 for e in explanations if e['finding_category'].startswith('combined'))}**",
        f"- Exclusions (incomplete evidence): **{len(exclusions)}**",
        "",
        "## Evidence retrieval",
        "",
        f"- Findings with ≥1 evidence row: **{len(with_ev)}/{len(unified)}** ({ev_rate:.1%})",
        f"- Complete evidence: **{len(complete)}**",
        f"- Partial evidence: **{len(partial)}**",
        f"- Insufficient evidence: **{len(insuff)}**",
        "",
        "## Relationships",
        "",
        f"- Related pairs: **{len(related)}**",
        f"- Potentially related pairs: **{len(pot)}**",
        f"- Not related pairs (audited same company-year): **{len(unrelated)}**",
        f"- Relationship type mix: `{dict(Counter(r['relationship_type'] for r in relationships))}`",
        "",
        "## Synthetic tests",
        "",
        f"- Pass: **{syn_pass}/{len(synthetic)}**",
        "",
        "## Validation checks",
        "",
        f"- Pass: **{check_pass}/{len(checks)}**",
        "",
    ]
    for c in checks:
        lines.append(f"- `{c['check_id']}`: **{c['result']}** — {c['detail']}")

    lines.extend(
        [
            "",
            "## Reproducibility",
            "",
            f"- Consecutive-run output hash match: **{'yes' if repro_ok else 'no'}**",
            "",
            "## Source integrity (Phase 6–8 unchanged)",
            "",
            f"- Pre/post hash equality: **{'yes' if integrity_ok else 'NO — INVESTIGATE'}**",
            "",
            "| Path | SHA256 (after) |",
            "| --- | --- |",
        ]
    )
    for row in integrity_after:
        lines.append(f"| `{row['path']}` | `{row['sha256']}` |")

    proceed = (
        syn_pass == len(synthetic)
        and check_pass == len(checks)
        and integrity_ok
        and repro_ok
        and len(unified) == len(p7) + len(p8)
        and len(complete) + len(partial) > 0
    )
    lines.extend(
        [
            "",
            "## Known limitations",
            "",
            "1. Explanations describe unusualness / inconsistency signals — not fraud.",
            "2. Concept links are heuristic; related ≠ independent confirmation.",
            "3. Phase 8 R5 remains unevaluable (no PPE metrics in Phase 6).",
            "4. Partial evidence when observation IDs or peer stats are incomplete.",
            "5. No calibrated confidence or fraud probability is produced.",
            "",
            "## Recommendation for Phase 10",
            "",
        ]
    )
    if proceed:
        lines.append(
            "**Yes — proceed to Phase 10** for packaging analyst-facing investigation briefs "
            "or trustworthy report assembly, provided Phase 10 keeps Phase 7/8 engines separable, "
            "preserves provenance, and continues to avoid fraud classification language."
        )
    else:
        lines.append(
            "**Not yet** — resolve failed validation/synthetic/reproducibility/integrity checks first."
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def hash_output_dir(out_dir: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(out_dir.glob("*.csv")):
        h.update(path.name.encode())
        h.update(file_sha256(path).encode())
    return h.hexdigest()


def main() -> None:
    integrity_before = source_integrity_hashes()

    result = run_phase9(ROOT)
    write_outputs(OUT, result)

    data = load_phase_inputs(ROOT)
    by_id = index_observations_by_id(data["observations"])
    checks = validate_outputs(root=ROOT, result=result, by_id=by_id)
    write_csv(OUT / "validation_checks.csv", checks)

    hash1 = hash_output_dir(OUT)

    # Reproducibility: second run
    result2 = run_phase9(ROOT)
    write_outputs(OUT, result2)
    hash2 = hash_output_dir(OUT)
    repro_ok = hash1 == hash2

    integrity_after = source_integrity_hashes()
    write_csv(OUT / "source_integrity_hashes.csv", integrity_after)

    write_methodology(OUT / "phase9_methodology.md")
    # Ensure schema inspection report remains present
    if not (OUT / "schema_inspection_report.md").exists():
        raise SystemExit("schema_inspection_report.md missing — required pre-implementation artifact")

    write_evaluation(
        OUT / "phase9_evaluation_report.md",
        result=result2,
        checks=checks,
        integrity_before=integrity_before,
        integrity_after=integrity_after,
        repro_ok=repro_ok,
    )

    syn = result2["synthetic_test_results"]
    syn_pass = sum(1 for s in syn if s["test_result"] == "pass")
    print("Phase 9 complete:", OUT)
    print(
        {
            "unified": len(result2["unified_findings"]),
            "p7": result2["meta"]["p7_findings"],
            "p8": result2["meta"]["p8_findings"],
            "evidence_rows": len(result2["finding_evidence"]),
            "explanations": len(result2["explanations"]),
            "relationships": len(result2["finding_relationships"]),
            "related": sum(
                1
                for r in result2["finding_relationships"]
                if r["relationship_type"] == "related"
            ),
            "synthetic": f"{syn_pass}/{len(syn)}",
            "validation": f"{sum(1 for c in checks if c['result']=='pass')}/{len(checks)}",
            "reproducible": repro_ok,
            "source_integrity": integrity_before == integrity_after,
        }
    )


if __name__ == "__main__":
    main()
