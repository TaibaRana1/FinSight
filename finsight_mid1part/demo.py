"""
FinSight FYP-1 Mid Evaluation — live demo script for the panel.

Walks the 7 required stages in order and proves the core claim:
  generate a financial report → independently catch a wrong number in it.

Run (from this folder):
    python demo.py
"""
from __future__ import annotations

from src.pipeline import build_store
from src.writer import generate_report
from src.extract import extract_claims
from src.verify import verify_report
from src.demo_tools import inject_numeric_error


TICKER = "AAPL"
PERIOD = "FY2024"
SOURCE = "sample"


def section(title: str) -> None:
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def main() -> None:
    section("1-3  Ingest -> clean/align -> compute 5 metrics (Python only)")
    store, check = build_store(TICKER, SOURCE, save=False)
    print(f"Company: {TICKER}  |  source: {SOURCE}  |  period: {PERIOD}")
    if check["warnings"]:
        print("Warnings:", "; ".join(check["warnings"]))

    names = ("RevenueGrowth", "GrossMargin", "NetMargin", "DebtToEquity", "CurrentRatio")
    for name in names:
        fact = store.get(TICKER, name, PERIOD)
        if fact is None:
            print(f"  {name}: missing")
        else:
            print(f"  {name:16} = {fact.value:>10.4f}  [{fact.id}]  inputs={fact.inputs}")

    section("4  Generate report (template writer; set ANTHROPIC_API_KEY for LLM)")
    report, mode = generate_report(store, TICKER, PERIOD, use_llm=False)
    print(f"Writer mode: {mode}\n")
    print(report)

    section("5  Extract numeric claims")
    claims = extract_claims(report)
    for c in claims:
        print(f"  {c.metric:16}  {c.value:>10.4f}  period={c.period}  text={c.text!r}")

    section("6-7  Verify claims + trust score")
    clean = verify_report(report, store, TICKER)
    print(f"Trust score: {clean.trust_score}%   counts={clean.counts}")
    print("Rule: Supported / (Supported + Contradicted) x 100")
    print("Unverifiable claims are excluded from the score (shown via coverage).")
    print("Temporal / citation flags are reported separately for auditability.")

    section("DEMO PROOF  Change revenue growth -> 18.0% and re-verify")
    broken = inject_numeric_error(report, "RevenueGrowth", "18.0%")
    print("Edited sentence fragment:")
    for line in broken.splitlines():
        if "18.0%" in line or "revenue growth" in line.lower():
            print(" ", line)
    bad = verify_report(broken, store, TICKER)
    flagged = [r for r in bad.results if r.verdict == "Contradicted"]
    print(f"\nTrust score after edit: {bad.trust_score}%")
    for r in flagged:
        print(f"  CAUGHT  metric={r.claim.metric}  report={r.claim.value}  "
              f"evidence={r.expected}  id={r.evidence_id}")
        for issue in r.issues:
            print(f"          {issue}")

    print("\nDone. Open the UI with:  streamlit run app/streamlit_app.py")
    print("Or Flask mid-eval page:   python ../app.py  ->  http://127.0.0.1:5000/mid1")


if __name__ == "__main__":
    main()
