from app import app


def test_mid1_page_is_served():
    response = app.test_client().get("/mid1")
    assert response.status_code == 200
    assert b"FYP-1 Mid Evaluation" in response.data


def test_mid1_data_api_uses_sample_fixture():
    response = app.test_client().get("/api/mid1/companies/AAPL/data?source=sample")
    assert response.status_code == 200
    data = response.get_json()
    assert "FY2024" in data["periods"]
    revenue = next(f for f in data["facts"] if f["id"] == "AAPL-FY2024-Revenue")
    assert revenue["value"] == 391035


def test_mid1_generate_api_returns_verified_report():
    response = app.test_client().post(
        "/api/mid1/companies/AAPL/generate",
        json={"source": "sample", "period": "FY2024", "use_llm": False},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["generation_mode"] == "template"
    assert data["verification"]["trust_score"] == 100.0
    assert data["verification"]["counts"]["Supported"] > 0


def test_mid1_demo_errors_are_detected_by_verify_api():
    client = app.test_client()
    generated = client.post(
        "/api/mid1/companies/AAPL/generate",
        json={"source": "sample", "period": "FY2024", "use_llm": False},
    ).get_json()
    body = {"source": "sample", "report_text": generated["report_text"]}

    numeric = client.post(
        "/api/mid1/companies/AAPL/demo-error",
        json={**body, "action": "numeric"},
    ).get_json()
    numeric_verification = client.post(
        "/api/mid1/companies/AAPL/verify",
        json={**body, "report_text": numeric["report_text"]},
    ).get_json()["verification"]
    assert numeric_verification["counts"]["Contradicted"] == 1

    temporal = client.post(
        "/api/mid1/companies/AAPL/demo-error",
        json={**body, "action": "temporal"},
    ).get_json()
    temporal_verification = client.post(
        "/api/mid1/companies/AAPL/verify",
        json={**body, "report_text": temporal["report_text"]},
    ).get_json()["verification"]
    assert temporal_verification["counts"]["TemporalFlags"] >= 1


def test_mid1_api_rejects_unknown_ticker():
    response = app.test_client().get("/api/mid1/companies/UNKNOWN/data?source=sample")
    assert response.status_code == 422
