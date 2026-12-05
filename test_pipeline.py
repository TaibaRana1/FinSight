from data.sample_data import list_companies, get_company
from finance_engine import compute_all_metrics
from report_generator import generate_report
from claim_extractor import extract_claims
from verification_engine import verify_all
from temporal_checker import check_temporal_consistency
from trust_score import compute_trust_score
for item in list_companies():
    company = get_company(item["id"])
    metrics = compute_all_metrics(company)
    latest_period = company["latest_period"]
    report, mode, errors = generate_report(
        company, metrics, latest_period
    )
    claims = extract_claims(report)
    numeric, evaluative = verify_all(
        claims, company, metrics, latest_period
    )
    flags = check_temporal_consistency(
        claims["numeric_claims"], company, latest_period
    )
    score = compute_trust_score(numeric, evaluative, flags)
    print("\n===================================")
    print("COMPANY:", company["name"])
    print("MODE:", mode)
    print("NUMERIC CLAIMS:", len(numeric))
    print("VERIFIED:", score["verified_count"])
    print("MISMATCHES:", score["mismatch_count"])
    print("TRUST SCORE:", score["score"])
    print("INJECTED ERRORS:", len(errors))
    print("CLAIM STATUSES:")
    for claim in numeric:
        print(claim["metric"], ":", claim["status"])
