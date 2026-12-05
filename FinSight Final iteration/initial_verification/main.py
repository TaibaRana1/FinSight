"""Run FinSight initial verification and controlled negative tests."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

from rules import STATUS_CONTRADICTED, STATUS_SUPPORTED, STATUS_UNVERIFIABLE
from verify import (
    default_claims_path,
    default_cleaned_path,
    default_metrics_path,
    load_json,
    run_verification,
    verify_claims_document,
)


def _print_summary(document: dict) -> None:
    summary = document["summary"]
    print(f"Total: {summary['total_claims']}")
    print(f"Supported: {summary['supported']}")
    print(f"Contradicted: {summary['contradicted']}")
    print(f"Unverifiable: {summary['unverifiable']}")
    print()
    for row in document["results"]:
        print(
            f"{row['claim_id']}: {row['status']} | "
            f"{row['metric']} claimed={row['claimed_value']} "
            f"verified={row['verified_value']} {row['unit']} | "
            f"period={row['period']} | temporal_passed={row['temporal_check']['passed']}"
        )
        print(f"  reason: {row['reason']}")


def _run_controlled_tests(cleaned: dict, metrics: dict, base_claims: dict) -> list[dict]:
    """Temporary mutated claim copies only — originals are never written back."""
    results = []

    def check(name: str, mutate, expect_status: str) -> None:
        doc = copy.deepcopy(base_claims)
        mutate(doc["claims"][0] if name != "missing_evidence_on_growth" else doc["claims"][2], doc)
        # specialized mutations may target specific claims
        report = verify_claims_document(doc, cleaned, metrics)
        # Find the mutated claim result by claim_id used in mutation
        status = report["results"][0]["status"]
        # For growth-targeted tests, find C003
        if name in {"wrong_period_growth", "missing_evidence_on_growth", "bad_number_growth"}:
            status = next(r["status"] for r in report["results"] if r["claim_id"] == "C003")
        ok = status == expect_status
        results.append(
            {
                "test": name,
                "expected_status": expect_status,
                "got_status": status,
                "passed": ok,
            }
        )
        print(f"[TEST] {name}: expected={expect_status} got={status} -> {'PASS' if ok else 'FAIL'}")

    # 1) Incorrect numerical claim on Revenue (C001)
    def bad_revenue(claim, _doc):
        claim["claimed_value"] = 12.0  # far from ~80.4

    check("incorrect_numerical_revenue", bad_revenue, STATUS_CONTRADICTED)

    # 2) Wrong financial period on evidence ID for C001 while keeping period label
    def wrong_evidence_period(claim, _doc):
        claim["evidence_id"] = "SYS-FY2024-Revenue"  # wrong year vs claim.period FY2025
        # keep claimed value as FY2025 amount so number may still match period evidence

    check("wrong_evidence_period", wrong_evidence_period, STATUS_UNVERIFIABLE)

    # 3) Missing evidence ID + unknown metric path via wiped evidence and impossible metric key
    def missing_evidence(claim, _doc):
        claim["evidence_id"] = "SYS-FY2025-DoesNotExist"
        claim["claimed_value"] = 80.4

    check("missing_evidence_id", missing_evidence, STATUS_UNVERIFIABLE)

    # 4) Unit mismatch on revenue
    def unit_mismatch(claim, _doc):
        claim["unit"] = "%"

    check("unit_mismatch_revenue", unit_mismatch, STATUS_UNVERIFIABLE)

    # 5) Bad growth number on C003
    def bad_growth(claim, doc):
        # mutate C003 specifically
        for c in doc["claims"]:
            if c["claim_id"] == "C003":
                c["claimed_value"] = 50.0

    def _mutate_growth_only(claim, doc):
        bad_growth(claim, doc)

    # custom runner for C003
    doc = copy.deepcopy(base_claims)
    for c in doc["claims"]:
        if c["claim_id"] == "C003":
            c["claimed_value"] = 50.0
            break
    report = verify_claims_document(doc, cleaned, metrics)
    status = next(r["status"] for r in report["results"] if r["claim_id"] == "C003")
    ok = status == STATUS_CONTRADICTED
    results.append(
        {
            "test": "incorrect_numerical_growth",
            "expected_status": STATUS_CONTRADICTED,
            "got_status": status,
            "passed": ok,
        }
    )
    print(f"[TEST] incorrect_numerical_growth: expected={STATUS_CONTRADICTED} got={status} -> {'PASS' if ok else 'FAIL'}")

    # 6) Wrong period on growth claim (claim says FY2024 but cites FY2025 growth id / value)
    doc = copy.deepcopy(base_claims)
    for c in doc["claims"]:
        if c["claim_id"] == "C003":
            c["period"] = "FY2024"
            c["evidence_id"] = "SYS-FY2025-RevenueGrowth"
            break
    report = verify_claims_document(doc, cleaned, metrics)
    status = next(r["status"] for r in report["results"] if r["claim_id"] == "C003")
    ok = status == STATUS_UNVERIFIABLE
    results.append(
        {
            "test": "wrong_period_growth",
            "expected_status": STATUS_UNVERIFIABLE,
            "got_status": status,
            "passed": ok,
        }
    )
    print(f"[TEST] wrong_period_growth: expected={STATUS_UNVERIFIABLE} got={status} -> {'PASS' if ok else 'FAIL'}")

    # Silence unused helper warning path
    _ = _mutate_growth_only
    return results


def main() -> int:
    print("=== FinSight Initial Verification ===")
    print(f"claims : {default_claims_path()}")
    print(f"cleaned: {default_cleaned_path()}")
    print(f"metrics: {default_metrics_path()}")
    print()

    document = run_verification()
    print("----- Live verification (13 claims) -----")
    _print_summary(document)
    print(f"\nOutput: {document['_output_path']}")

    print("\n----- Controlled tests (temporary copies only) -----")
    cleaned = load_json(default_cleaned_path())
    metrics = load_json(default_metrics_path())
    base_claims = load_json(default_claims_path())

    # Ensure originals are untouched by writing a temp verification of a mutated copy
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        mutated = copy.deepcopy(base_claims)
        mutated["claims"][0]["claimed_value"] = 1.0
        mutated_claims_path = tmp_path / "mutated_claims.json"
        mutated_out = tmp_path / "mutated_verification.json"
        mutated_claims_path.write_text(json.dumps(mutated, indent=2), encoding="utf-8")
        run_verification(
            claims_path=mutated_claims_path,
            cleaned_path=default_cleaned_path(),
            metrics_path=default_metrics_path(),
            output_path=mutated_out,
        )
        # originals must still match pre-test content
        reloaded = load_json(default_claims_path())
        assert reloaded == base_claims, "Original claims file was modified"
        print("[TEST] original_claims_unchanged -> PASS")

        test_results = _run_controlled_tests(cleaned, metrics, base_claims)
        all_pass = all(t["passed"] for t in test_results)
        print(f"\nControlled tests passed: {sum(t['passed'] for t in test_results)}/{len(test_results)}")

    print("\n===== FINAL SUMMARY =====")
    print(f"Files output: {document['_output_path']}")
    print(
        f"Live counts: Supported={document['summary']['supported']}, "
        f"Contradicted={document['summary']['contradicted']}, "
        f"Unverifiable={document['summary']['unverifiable']}"
    )
    return 0 if document["summary"]["contradicted"] == 0 and all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
