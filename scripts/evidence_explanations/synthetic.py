"""Synthetic validation cases for Phase 9 (separate from real outputs)."""
from __future__ import annotations

from evidence_explanations.concepts import classify_relationship, concepts_for_p7, concepts_for_p8
from evidence_explanations.evidence import observation_to_evidence, split_ids
from evidence_explanations.explain_templates import explain_cross, explain_peer


def run_synthetic_tests() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(test_id: str, description: str, ok: bool, detail: str = "") -> None:
        rows.append(
            {
                "test_id": test_id,
                "description": description,
                "test_result": "pass" if ok else "fail",
                "detail": detail,
                "dataset_partition": "synthetic_only",
            }
        )

    # 1. Peer finding complete evidence template
    peer_internal = {
        "unified": {
            "explanation_id": "EXP_SYN_P7",
            "source_finding_id": "SYN_P7_1",
            "company_id": "SYNCO",
            "company_name": "Synthetic Co",
            "sector": "cement",
            "financial_year": "2024",
            "reporting_basis": "separate",
            "evidence_completeness": "complete",
            "missing_evidence_notes": "",
        },
        "finding": {
            "financial_metric": "net_profit_margin",
            "methods_flagged": "z_score;modified_z_score;iqr",
            "method_agreement_count": "3",
            "anomaly_direction": "above_peers",
        },
        "peer_stats": {
            "observed_value": "0.25",
            "peer_group_median": "0.10",
            "peer_group_mean": "0.11",
            "peer_group_stdev": "0.02",
            "peer_group_mad": "0.015",
            "peer_group_size": "4",
            "peer_company_ids": "A;B;C;D",
            "methods_flagged": "z_score;modified_z_score;iqr",
            "method_agreement_count": "3",
            "anomaly_direction": "above_peers",
        },
        "evidence": [
            {
                "metric_name": "profit_after_tax",
                "financial_value": "100",
                "original_statement_label": "Profit after tax",
                "report_filename": "FY2024.pdf",
                "pdf_page": "50",
            }
        ],
    }
    peer_exp = explain_peer(peer_internal)
    peer_text = peer_exp["explanation_text"]
    peer_text_l = peer_text.lower()
    add(
        "SYN_P9_01_peer_complete",
        "Peer-relative finding with complete evidence produces explanation",
        "0.25" in peer_text
        and ("0.1" in peer_text)  # display formatting may render 0.10 as 0.1
        and "peer median" in peer_text_l
        and "not a fraud classification" in peer_text_l,
        peer_text[:120],
    )

    # 2. Cross-statement complete
    cross_internal = {
        "unified": {
            "explanation_id": "EXP_SYN_P8",
            "source_finding_id": "SYN_P8_1",
            "company_id": "SYNCO",
            "company_name": "Synthetic Co",
            "sector": "cement",
            "financial_year": "2024",
            "reporting_basis": "separate",
            "evidence_completeness": "complete",
            "missing_evidence_notes": "",
        },
        "finding": {
            "rule_id": "R2",
            "rule_name": "revenue_vs_trade_receivables",
            "detection_condition": "recv_growth>=0.30_and_gap_vs_revenue_growth>=0.25",
            "direction_of_deviation": "receivables_outpace_revenue",
            "observed_financial_values": "revenue=105;trade_receivables=160",
            "historical_comparison_values": "revenue=100;trade_receivables=100",
            "calculated_growth_rates_and_ratios": "revenue_growth=0.05;receivables_growth=0.6",
        },
        "evidence": [
            {
                "metric_name": "revenue",
                "financial_value": "105",
                "original_statement_label": "Revenue",
                "report_filename": "FY2024.pdf",
                "pdf_page": "10",
            }
        ],
    }
    cross_exp = explain_cross(cross_internal)
    add(
        "SYN_P9_02_cross_complete",
        "Cross-statement finding with complete evidence",
        "R2" in cross_exp["explanation_text"] and "not fraud" in cross_exp["explanation_text"].lower(),
        cross_exp["finding_category"],
    )

    # 3. Genuinely related P7 OCF/PAT and P8 R1
    rel, shared, reason, _ = classify_relationship(
        company_id_1="SYNCO",
        company_id_2="SYNCO",
        year_1="2024",
        year_2="2024",
        basis_1="separate",
        basis_2="separate",
        concepts_1=concepts_for_p7("operating_cash_flow_to_net_profit"),
        concepts_2=concepts_for_p8("R1"),
        id_1="a",
        id_2="b",
    )
    add(
        "SYN_P9_03_related_ocf_r1",
        "OCF/PAT peer metric related to R1",
        rel == "related" and "earnings_cash_conversion" in shared,
        f"{rel}|{shared}|{reason}",
    )

    # 4. Unrelated same company-year (margin vs inventory rule)
    rel2, _, reason2, _ = classify_relationship(
        company_id_1="SYNCO",
        company_id_2="SYNCO",
        year_1="2024",
        year_2="2024",
        basis_1="separate",
        basis_2="separate",
        concepts_1=concepts_for_p7("current_ratio"),
        concepts_2=concepts_for_p8("R3"),
        id_1="a",
        id_2="b",
    )
    add(
        "SYN_P9_04_unrelated_same_cy",
        "Current ratio not related to inventory vs COS",
        rel2 == "not_related",
        reason2,
    )

    # 5. Different reporting bases
    rel3, _, reason3, _ = classify_relationship(
        company_id_1="SYNCO",
        company_id_2="SYNCO",
        year_1="2024",
        year_2="2024",
        basis_1="separate",
        basis_2="consolidated",
        concepts_1=concepts_for_p7("operating_cash_flow_to_net_profit"),
        concepts_2=concepts_for_p8("R1"),
        id_1="a",
        id_2="b",
    )
    add(
        "SYN_P9_05_basis_mismatch",
        "Different reporting bases never mixed",
        rel3 == "not_related" and "basis" in reason3,
        reason3,
    )

    # 6. Missing financial observation
    ev = observation_to_evidence(
        explanation_id="X",
        source_finding_id="Y",
        row={
            "metric_name": "revenue",
            "observation_id": "OID1",
            "analysis_value_pkr": "",
            "original_value_text": "",
            "currency": "PKR",
            "unit": "",
            "financial_year": "2024",
            "reporting_basis": "separate",
            "source_report_filename": "FY2024.pdf",
            "source_pdf_relative_path": "x.pdf",
            "source_pdf_page_number": "1",
            "extraction_method": "test",
            "extraction_confidence": "1",
            "validation_status": "ok",
            "availability_status": "missing",
            "period_designation": "current",
            "original_reported_label": "Revenue",
        },
        retrieval_method="synthetic",
    )
    add(
        "SYN_P9_06_missing_value_not_invented",
        "Missing observation value is left blank (not invented)",
        ev["financial_value"] == "",
        repr(ev["financial_value"]),
    )

    # 7. Missing PDF page
    ev2 = observation_to_evidence(
        explanation_id="X",
        source_finding_id="Y",
        row={
            "metric_name": "revenue",
            "observation_id": "OID2",
            "analysis_value_pkr": "10",
            "currency": "PKR",
            "unit": "PKR",
            "financial_year": "2024",
            "reporting_basis": "separate",
            "source_report_filename": "FY2024.pdf",
            "source_pdf_relative_path": "x.pdf",
            "source_pdf_page_number": "",
            "extraction_method": "test",
            "extraction_confidence": "1",
            "validation_status": "ok",
            "availability_status": "available",
            "period_designation": "current",
            "original_reported_label": "Revenue",
        },
        retrieval_method="synthetic",
    )
    add(
        "SYN_P9_07_missing_pdf_page",
        "Missing PDF page remains empty (not fabricated)",
        ev2["pdf_page"] == "",
        repr(ev2["pdf_page"]),
    )

    # 8. Missing peer statistics → partial peer explanation path
    peer_missing = dict(peer_internal)
    peer_missing["unified"] = dict(peer_internal["unified"])
    peer_missing["unified"]["evidence_completeness"] = "partial"
    peer_missing["unified"]["missing_evidence_notes"] = "missing_peer_statistics"
    peer_missing["peer_stats"] = {
        "observed_value": "0.25",
        "peer_group_median": "",
        "peer_group_size": "",
        "peer_company_ids": "",
        "methods_flagged": "z_score",
        "method_agreement_count": "1",
        "anomaly_direction": "above_peers",
        "peer_group_mean": "",
        "peer_group_stdev": "",
        "peer_group_mad": "",
    }
    exp_miss = explain_peer(peer_missing)
    add(
        "SYN_P9_08_missing_peer_stats",
        "Missing peer stats reflected in limitations/partial path",
        "partial" in exp_miss["limitations"].lower()
        or "unavailable" in exp_miss["explanation_text"].lower(),
        exp_miss["limitations"][:100],
    )

    # 9. Duplicate source finding IDs — split_ids uniqueness handling
    ids = split_ids("A;B;A;C")
    add(
        "SYN_P9_09_duplicate_ids_parse",
        "Observation ID parser returns all tokens (caller may dedupe)",
        ids == ["A", "B", "A", "C"],
        str(ids),
    )

    # 10. Negative / zero values preserved
    ev3 = observation_to_evidence(
        explanation_id="X",
        source_finding_id="Y",
        row={
            "metric_name": "profit_after_tax",
            "observation_id": "OID3",
            "analysis_value_pkr": "-5000.0",
            "currency": "PKR",
            "unit": "PKR",
            "financial_year": "2024",
            "reporting_basis": "separate",
            "source_report_filename": "FY2024.pdf",
            "source_pdf_relative_path": "x.pdf",
            "source_pdf_page_number": "12",
            "extraction_method": "test",
            "extraction_confidence": "1",
            "validation_status": "ok",
            "availability_status": "available",
            "period_designation": "current",
            "original_reported_label": "Loss",
        },
        retrieval_method="synthetic",
    )
    add(
        "SYN_P9_10_negative_value_preserved",
        "Negative financial values preserved exactly",
        ev3["financial_value"] == "-5000.0",
        ev3["financial_value"],
    )

    # 11. Multiple detection methods agreeing
    add(
        "SYN_P9_11_multi_method_in_text",
        "Multi-method agreement appears in peer explanation",
        "method agreement count=3" in peer_exp["explanation_text"],
        peer_exp["detection_methods"],
    )

    # 12. Partial evidence status
    peer_partial = dict(peer_internal)
    peer_partial["unified"] = dict(peer_internal["unified"])
    peer_partial["unified"]["evidence_completeness"] = "insufficient"
    peer_partial["unified"]["missing_evidence_notes"] = "observation_id_not_found:X"
    peer_partial["evidence"] = []
    exp_ins = explain_peer(peer_partial)
    add(
        "SYN_P9_12_insufficient_evidence",
        "Insufficient evidence explanation does not invent pages/values",
        "could not be retrieved" in exp_ins["explanation_text"]
        and "page" not in exp_ins["explanation_text"].lower().split("retrieved")[0],
        exp_ins["explanation_text"][:140],
    )

    # Debt-to-equity vs R4 related
    rel4, shared4, _, _ = classify_relationship(
        company_id_1="SYNCO",
        company_id_2="SYNCO",
        year_1="2024",
        year_2="2024",
        basis_1="separate",
        basis_2="separate",
        concepts_1=concepts_for_p7("debt_to_equity"),
        concepts_2=concepts_for_p8("R4"),
        id_1="a",
        id_2="b",
    )
    add(
        "SYN_P9_13_debt_r4_related",
        "Debt-to-equity related to borrowings vs finance costs",
        rel4 == "related",
        f"{rel4}|{shared4}",
    )

    return rows
