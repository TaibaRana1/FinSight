"""Audit B: trust-score behaviour, missing-PDF fallback, and basis/period/unit/sign handling.

Unlike audit A this one imports the application code on purpose: it exercises the trust
formula (mid2_web._trust) and the verifier's behaviour when PDFs are unavailable.

  1. Trust formula: fixed synthetic claim mixes (PDF-supported, PDF-contradicted, mixed-evidence
     contradicted, Stage B-only, unverifiable) must give the documented scores, and coverage
     must scale the score.
  2. Missing PDFs: re-running the verifier for NML, KOHC FY2025 and SYS FY2025 with a PDF source
     that returns nothing must never produce an independent_pdf (or mixed_evidence) claim.
  3. Every stored PDF read: page basis agrees with the report basis, the column year equals the
     claim period, the PDF is the expected filing year, and printed negatives are negative.

Usage:
    python tests/audits/audit_behaviour.py [--root REPO]

Exit code 0 when everything passes, 1 otherwise. Writes nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[3]
FFI_NAME = "FinSight Final iteration"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repository root")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    ffi = root / FFI_NAME
    sys.path[:0] = [str(root), str(ffi)]
    import mid2_web  # noqa: E402
    from initial_verification import pdf_verify as pv  # noqa: E402
    from run_context import SYS_CONTEXT, company_context, using_context  # noqa: E402

    failures = []

    print("== 1. trust formula")
    cov = {"coverage_pct": 100.0, "missing": 0, "inconsistent": 0, "derived": 0,
           "gaps_in_reported_periods": 0}

    def row(status, ind, outcome, **pdf):
        return {"claim_id": "x", "status": status, "independence": ind,
                "pdf_verification": {"outcome": outcome, **pdf}}

    S = row("Supported", "independent_pdf", "Supported")
    C = row("Contradicted", "independent_pdf", "Contradicted")
    M = row("Contradicted", "mixed_evidence", "Contradicted", independence="mixed_evidence")
    L = row("Supported", "limited_independence", "Unverifiable")
    U = row("Unverifiable", "unverifiable", "Unverifiable")
    B = row("Unverifiable", "unverifiable", "Unverifiable", input_contradicted=True)
    cases = {
        "4 PDF-supported": ([S] * 4, 100.0),
        "3 PDF + 1 PDF-contradicted": ([S] * 3 + [C], 75.0),
        "3 PDF + 1 mixed-contradicted": ([S] * 3 + [M], 75.0),
        "3 PDF + 1 Stage B-only": ([S] * 3 + [L], 87.5),
        "3 PDF + 1 unverifiable": ([S] * 3 + [U], 75.0),
        "3 PDF + 1 input-contradicted": ([S] * 3 + [B], 75.0),
        "4 Stage B-only": ([L] * 4, 50.0),
        "4 PDF-contradicted": ([C] * 4, 0.0),
    }
    for name, (res, want) in cases.items():
        t = mid2_web._trust({}, cov, prior="FY2024", independent_prior=True, legacy=False, results=res)
        ok = t["trust_score"] == want
        print(f"  {name:32s} trust={t['trust_score']:6} expected={want:6} "
              f"pdfC={t['pdf_contradicted_claims']} mixedC={t['mixed_contradicted_claims']} "
              f"{'OK' if ok else 'FAIL'}")
        if not ok:
            failures.append(f"trust {name}")
    t = mid2_web._trust({}, cov, prior="FY2024", independent_prior=True, legacy=False, results=[S, C, M, L])
    if (t["pdf_contradicted_claims"], t["mixed_contradicted_claims"]) != (1, 1):
        failures.append("trust does not separate PDF and mixed contradictions")
    t = mid2_web._trust({}, dict(cov, coverage_pct=75.0), prior="FY2024", independent_prior=True,
                        legacy=False, results=[S] * 4)
    print("  coverage 75% scales 4 PDF-supported to", t["trust_score"])
    if t["trust_score"] != 75.0:
        failures.append("coverage scaling")

    print("== 2. missing PDFs never give independent status")
    no_pdfs = pv.PdfPageSource(lambda rel: None)
    for T in ("NML", "KOHC", "SYS"):
        FY = "FY2025"
        if T == "SYS":
            ctx = SYS_CONTEXT
        else:
            reg = json.loads((ffi / f"data/companies/{T}/{FY}/run_manifest.json")
                             .read_text(encoding="utf-8"))["registry_entry"]
            ctx = company_context(T, FY, name=reg["name"], prior_period=reg.get("prior_period"),
                                  basis=reg["basis"], tier=reg.get("tier"))
        with using_context(ctx):
            claims = json.loads(Path(ctx.claims_path).read_text(encoding="utf-8"))
            cleaned = json.loads(Path(ctx.clean_path).read_text(encoding="utf-8"))
            doc = pv.verify_claims_against_pdf(claims, cleaned, source=no_pdfs)
            iv = json.loads(Path(ctx.independent_verification_path).read_text(encoding="utf-8"))
            for r in iv["results"]:  # start from the reference-store result, not the stored merge
                r.pop("pdf_verification", None)
                r["status"] = r.get("reference_store_status", r["status"])
                r["verification_mode"] = r.get("reference_store_mode")
            merged = pv.apply_pdf_verification(iv, doc)
        ind = Counter(r["independence"] for r in merged["results"])
        ok = not ind.get("independent_pdf") and not ind.get("mixed_evidence")
        print(f"  {T} {FY}: PDF outcomes {dict(Counter(r['outcome'] for r in doc['results']))} | "
              f"merged independence {dict(ind)} | {'OK' if ok else 'FAIL'}")
        if not ok:
            failures.append(f"missing PDF {T}")

    print("== 3. basis / period / filing year / sign across every stored PDF read")
    cnt, bad = Counter(), []
    norm = {"standalone": "unconsolidated", "separate": "unconsolidated"}.get
    for d in sorted((ffi / "data/companies").glob("*/FY*")):
        T, FY = d.parent.name, d.name
        man = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
        basis, fy = man.get("basis"), int(FY[2:])
        doc = json.loads((d / f"{T}_{FY}_pdf_verification.json").read_text(encoding="utf-8"))

        def leaves(inputs):
            for i in inputs:
                if i.get("components"):
                    yield from leaves(i["components"])
                else:
                    yield i

        for r in doc["results"]:
            for i in leaves(r.get("inputs", [])):
                if not i.get("ok"):
                    continue
                cnt["reads"] += 1
                pb = i.get("page_basis")
                cnt[f"page_basis={pb}"] += 1
                if pb and (norm(pb) or pb) != (norm(basis) or basis):
                    bad.append(("basis", T, FY, r["claim_id"], pb, basis))
                m = re.search(r"column (\d{4})", i.get("reason", ""))
                if not m or int(m.group(1)) != int(i["period"][2:]):
                    bad.append(("column_year", T, FY, i["metric"], i["period"], i.get("reason")))
                doc_year = int(re.search(r"(\d{4})", Path(i["pdf_path"]).name).group(1))
                if doc_year != (fy - 1 if i.get("value_basis") == "original" else fy):
                    bad.append(("filing_year", T, FY, r["claim_id"], i["pdf_path"]))
                cnt[f"unit={i.get('unit')}"] += 1
                if i["value_text"].startswith("("):
                    cnt["negative_reads"] += 1
                    if i["value_pkr"] >= 0:
                        bad.append(("sign", T, FY, i["line"]))
    print(json.dumps(cnt, indent=1))
    print("  violations:", len(bad))
    for b in bad[:15]:
        print("   ", b)
    if bad:
        failures.append(f"{len(bad)} basis/period/sign violations")

    print("AUDIT B:", "PASS" if not failures else "FAIL " + "; ".join(failures))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
