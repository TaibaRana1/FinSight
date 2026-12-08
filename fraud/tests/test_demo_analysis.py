from flask import Flask

from fraud.api import create_fraud_blueprint


def create_client():
    app = Flask(__name__)
    app.register_blueprint(create_fraud_blueprint())
    return app.test_client()


def test_company_analysis_endpoints_are_removed():
    client = create_client()

    assert client.get("/api/fraud/companies").status_code == 404
    assert client.post("/api/fraud/company-analysis", json={"companyId": "DGKC"}).status_code == 404


def test_uploaded_ledger_analysis_and_document_scan_remain_disabled():
    client = create_client()

    analysis = client.post(
        "/api/fraud/analyze",
        json={
            "role": "admin",
            "graphSource": "ledger",
            "transactions": [{"id": "TX-1", "vendorId": "V-1", "amount": 100}],
        },
    )
    document_scan = client.post(
        "/api/fraud/scan-docs",
        json={"role": "admin", "graphSource": "ledger", "docs": []},
    )

    assert analysis.status_code == 410
    assert document_scan.status_code == 410


def test_builtin_demo_analysis_still_runs():
    response = create_client().post(
        "/api/fraud/analyze",
        json={"role": "admin", "graphSource": "planted", "reportType": "10-K"},
    )

    assert response.status_code == 200
    result = response.get_json()["result"]
    assert result["graphSource"] == "planted"
    assert len(result["transactions"]) == 44
