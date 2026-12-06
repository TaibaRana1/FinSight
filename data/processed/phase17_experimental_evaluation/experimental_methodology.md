# Phase 17B Experimental Methodology

## Inputs
- Stage B `corrected_observations.csv` mapped to analytic fields (`remediation_*` → `analysis_value_pkr` / `availability_status`).
- Quarantined rows excluded.
- Experimental eligibility = canonical gates + Phase 17A `PROMOTE` decisions for ILP/LUCK detector-specific flags only.
- Canonical CSV **not** modified.

## Detectors executed
- Peer-relative: Phase 14 algorithm (`run_phase14_peer`) — harmonized standalone, primary n≥4, extended n=3 multi-method ≥2.
- Cross-statement: Phase 13 `run_phase13_cross` (unchanged thresholds/rules).
- Historical: Phase 13 `run_phase13_historical` (unchanged pool/Z/IQR rules).

## Promotions applied
[
  {
    "company_id": "ILP",
    "detector": "peer_relative",
    "decision": "PROMOTE",
    "frozen_participate": "no",
    "phase16_data_supports": "yes",
    "existing_eligibility_requirements": "Phase12B/14: same industry; never mix consol vs standalone; separate|unconsolidated\u2192standalone for grouping; eligible cell requires \u22653 issuers with \u22653 pairwise-common indicators; Ready if \u22652 eligible cells across \u22652 years; Partial if \u22651 cell; participate if Ready|Partial; primary scoring n\u22654; extended n=3 multi-method",
    "requirements_satisfied": "peer_class=Ready;eligible_harmonized_cells=7;industry=textile;appears_in_primary_n4_cell",
    "requirements_failed": "",
    "missing_evidence_or_observations": "",
    "usable_financial_years": "2021;2022;2023;2024;2025",
    "consecutive_usable_years": "5",
    "reporting_bases": "consolidated;separate;unconsolidated",
    "industry": "textile",
    "computed_readiness_class": "Ready",
    "supporting_observation_ids_sample": "ILP_FY2021_SEPARATE_CF_investing_cash_flow_CUR_2021;ILP_FY2021_SEPARATE_CF_financing_cash_flow_CUR_2021;ILP_FY2021_SEPARATE_FP_inventory_CUR_2021;ILP_FY2021_SEPARATE_FP_trade_receivables_CUR_2021;ILP_FY2021_SEPARATE_FP_cash_and_cash_equivalents_CUR_2021;ILP_FY2021_SEPARATE_FP_current_assets_CUR_2021;ILP_FY2021_SEPARATE_FP_total_assets_CUR_2021;ILP_FY2021_SEPARATE_FP_long_term_borrowings_CUR_2021;ILP_FY2021_SEPARATE_FP_equity_CUR_2021;ILP_FY2021_SEPARATE_FP_short_term_borrowings_CUR_2021",
    "supporting_pdf_refs_sample": "data/raw/psx/textile/ILP/annual/FY2021.pdf#p101;data/raw/psx/textile/ILP/annual/FY2021.pdf#p96;data/raw/psx/textile/ILP/annual/FY2021.pdf#p97",
    "explanation": "Meets existing Phase12B/14 peer participation requirements on Stage B data (eligible harmonized peer cells; quarantines excluded).",
    "auto_promoted_globally": "no"
  },
  {
    "company_id": "ILP",
    "detector": "cross_statement",
    "decision": "PROMOTE",
    "frozen_participate": "no",
    "phase16_data_supports": "yes",
    "existing_eligibility_requirements": "Phase12B freeze Audit A pairs; same company-year-basis; Ready \u22656 testable pairs; Partial \u22651; participate if Ready|Partial; no indicator substitution",
    "requirements_satisfied": "testable_pairs=35;cross_class=Ready",
    "requirements_failed": "",
    "missing_evidence_or_observations": "missing_pat_vs_ocf_at_2021_consolidated;missing_revenue_vs_gross_profit_at_2021_consolidated;missing_revenue_vs_operating_profit_at_2021_consolidated;missing_assets_vs_liabilities_at_2021_consolidated;missing_liabilities_vs_equity_at_2021_consolidated;missing_ca_vs_cl_at_2021_consolidated;missing_borrowings_vs_finance_cost_at_2021_consolidated;missing_st_borrowings_vs_finance_cost_at_2021_consolidated;missing_pat_vs_ocf_at_2021_separate;missing_assets_vs_liabilities_at_2021_separate;missing_liabilities_vs_equity_at_2021_separate;missing_pat_vs_ocf_at_2021_unconsolidated",
    "usable_financial_years": "2021;2022;2023;2024;2025",
    "consecutive_usable_years": "5",
    "reporting_bases": "consolidated;separate;unconsolidated",
    "industry": "textile",
    "computed_readiness_class": "Ready",
    "supporting_observation_ids_sample": "ILP_FY2021_SEPARATE_CF_investing_cash_flow_CUR_2021;ILP_FY2021_SEPARATE_CF_financing_cash_flow_CUR_2021;ILP_FY2021_SEPARATE_FP_inventory_CUR_2021;ILP_FY2021_SEPARATE_FP_trade_receivables_CUR_2021;ILP_FY2021_SEPARATE_FP_cash_and_cash_equivalents_CUR_2021;ILP_FY2021_SEPARATE_FP_current_assets_CUR_2021;ILP_FY2021_SEPARATE_FP_total_assets_CUR_2021;ILP_FY2021_SEPARATE_FP_long_term_borrowings_CUR_2021;ILP_FY2021_SEPARATE_FP_equity_CUR_2021;ILP_FY2021_SEPARATE_FP_short_term_borrowings_CUR_2021",
    "supporting_pdf_refs_sample": "data/raw/psx/textile/ILP/annual/FY2021.pdf#p101;data/raw/psx/textile/ILP/annual/FY2021.pdf#p96;data/raw/psx/textile/ILP/annual/FY2021.pdf#p97",
    "explanation": "Meets existing cross-statement participation rule (testable_pairs=35, class=Ready) on Stage B.",
    "auto_promoted_globally": "no"
  },
  {
    "company_id": "ILP",
    "detector": "historical",
    "decision": "PROMOTE",
    "frozen_participate": "no",
    "phase16_data_supports": "yes",
    "existing_eligibility_requirements": "Phase12B: consecutive usable absolute-PKR years; Ready \u22653; Partial =2; participate if Ready|Partial (\u22652); missing years not zero; same reporting basis for YoY in detector",
    "requirements_satisfied": "consecutive_usable_years=5;hist_class=Ready;years=2021;2022;2023;2024;2025;multiple_bases_present_per_year_but_detector_keeps_basis_separate:2024,2025",
    "requirements_failed": "",
    "missing_evidence_or_observations": "",
    "usable_financial_years": "2021;2022;2023;2024;2025",
    "consecutive_usable_years": "5",
    "reporting_bases": "consolidated;separate;unconsolidated",
    "industry": "textile",
    "computed_readiness_class": "Ready",
    "supporting_observation_ids_sample": "ILP_FY2021_SEPARATE_CF_investing_cash_flow_CUR_2021;ILP_FY2021_SEPARATE_CF_financing_cash_flow_CUR_2021;ILP_FY2021_SEPARATE_FP_inventory_CUR_2021;ILP_FY2021_SEPARATE_FP_trade_receivables_CUR_2021;ILP_FY2021_SEPARATE_FP_cash_and_cash_equivalents_CUR_2021;ILP_FY2021_SEPARATE_FP_current_assets_CUR_2021;ILP_FY2021_SEPARATE_FP_total_assets_CUR_2021;ILP_FY2021_SEPARATE_FP_long_term_borrowings_CUR_2021;ILP_FY2021_SEPARATE_FP_equity_CUR_2021;ILP_FY2021_SEPARATE_FP_short_term_borrowings_CUR_2021",
    "supporting_pdf_refs_sample": "data/raw/psx/textile/ILP/annual/FY2021.pdf#p101;data/raw/psx/textile/ILP/annual/FY2021.pdf#p96;data/raw/psx/textile/ILP/annual/FY2021.pdf#p97",
    "explanation": "Meets existing historical participation rule (consecutive usable years=5 \u2265 2) on Stage B.",
    "auto_promoted_globally": "no"
  },
  {
    "company_id": "LUCK",
    "detector": "peer_relative",
    "decision": "PROMOTE",
    "frozen_participate": "no",
    "phase16_data_supports": "yes",
    "existing_eligibility_requirements": "Phase12B/14: same industry; never mix consol vs standalone; separate|unconsolidated\u2192standalone for grouping; eligible cell requires \u22653 issuers with \u22653 pairwise-common indicators; Ready if \u22652 eligible cells across \u22652 years; Partial if \u22651 cell; participate if Ready|Partial; primary scoring n\u22654; extended n=3 multi-method",
    "requirements_satisfied": "peer_class=Ready;eligible_harmonized_cells=10;industry=cement;appears_in_primary_n4_cell",
    "requirements_failed": "",
    "missing_evidence_or_observations": "",
    "usable_financial_years": "2021;2022;2023;2024;2025",
    "consecutive_usable_years": "5",
    "reporting_bases": "consolidated;unconsolidated",
    "industry": "cement",
    "computed_readiness_class": "Ready",
    "supporting_observation_ids_sample": "LUCK_FY2021_CONSOL_CF_operating_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_capital_expenditure_CUR_2021;LUCK_FY2021_CONSOL_CF_investing_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_financing_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_net_change_in_cash_CUR_2021;LUCK_FY2021_CONSOL_FP_inventory_CUR_2021;LUCK_FY2021_CONSOL_FP_trade_receivables_CUR_2021;LUCK_FY2021_CONSOL_FP_cash_and_cash_equivalents_CUR_2021;LUCK_FY2021_CONSOL_FP_current_assets_CUR_2021;LUCK_FY2021_CONSOL_FP_total_assets_CUR_2021",
    "supporting_pdf_refs_sample": "data/raw/psx/cement/LUCK/annual/FY2021.pdf#p236;data/raw/psx/cement/LUCK/annual/FY2021.pdf#p237;data/raw/psx/cement/LUCK/annual/FY2021.pdf#p239",
    "explanation": "Meets existing Phase12B/14 peer participation requirements on Stage B data (eligible harmonized peer cells; quarantines excluded).",
    "auto_promoted_globally": "no"
  },
  {
    "company_id": "LUCK",
    "detector": "cross_statement",
    "decision": "PROMOTE",
    "frozen_participate": "no",
    "phase16_data_supports": "yes",
    "existing_eligibility_requirements": "Phase12B freeze Audit A pairs; same company-year-basis; Ready \u22656 testable pairs; Partial \u22651; participate if Ready|Partial; no indicator substitution",
    "requirements_satisfied": "testable_pairs=34;cross_class=Ready",
    "requirements_failed": "",
    "missing_evidence_or_observations": "missing_revenue_vs_operating_profit_at_2021_consolidated;missing_assets_vs_liabilities_at_2021_consolidated;missing_liabilities_vs_equity_at_2021_consolidated;missing_borrowings_vs_finance_cost_at_2021_consolidated;missing_st_borrowings_vs_finance_cost_at_2021_consolidated;missing_revenue_vs_operating_profit_at_2021_unconsolidated;missing_assets_vs_liabilities_at_2021_unconsolidated;missing_liabilities_vs_equity_at_2021_unconsolidated;missing_borrowings_vs_finance_cost_at_2021_unconsolidated",
    "usable_financial_years": "2021;2022;2023;2024;2025",
    "consecutive_usable_years": "5",
    "reporting_bases": "consolidated;unconsolidated",
    "industry": "cement",
    "computed_readiness_class": "Ready",
    "supporting_observation_ids_sample": "LUCK_FY2021_CONSOL_CF_operating_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_capital_expenditure_CUR_2021;LUCK_FY2021_CONSOL_CF_investing_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_financing_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_net_change_in_cash_CUR_2021;LUCK_FY2021_CONSOL_FP_inventory_CUR_2021;LUCK_FY2021_CONSOL_FP_trade_receivables_CUR_2021;LUCK_FY2021_CONSOL_FP_cash_and_cash_equivalents_CUR_2021;LUCK_FY2021_CONSOL_FP_current_assets_CUR_2021;LUCK_FY2021_CONSOL_FP_total_assets_CUR_2021",
    "supporting_pdf_refs_sample": "data/raw/psx/cement/LUCK/annual/FY2021.pdf#p236;data/raw/psx/cement/LUCK/annual/FY2021.pdf#p237;data/raw/psx/cement/LUCK/annual/FY2021.pdf#p239",
    "explanation": "Meets existing cross-statement participation rule (testable_pairs=34, class=Ready) on Stage B.",
    "auto_promoted_globally": "no"
  },
  {
    "company_id": "LUCK",
    "detector": "historical",
    "decision": "PROMOTE",
    "frozen_participate": "no",
    "phase16_data_supports": "yes",
    "existing_eligibility_requirements": "Phase12B: consecutive usable absolute-PKR years; Ready \u22653; Partial =2; participate if Ready|Partial (\u22652); missing years not zero; same reporting basis for YoY in detector",
    "requirements_satisfied": "consecutive_usable_years=5;hist_class=Ready;years=2021;2022;2023;2024;2025;multiple_bases_present_per_year_but_detector_keeps_basis_separate:2021,2022,2023,2024,2025",
    "requirements_failed": "",
    "missing_evidence_or_observations": "",
    "usable_financial_years": "2021;2022;2023;2024;2025",
    "consecutive_usable_years": "5",
    "reporting_bases": "consolidated;unconsolidated",
    "industry": "cement",
    "computed_readiness_class": "Ready",
    "supporting_observation_ids_sample": "LUCK_FY2021_CONSOL_CF_operating_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_capital_expenditure_CUR_2021;LUCK_FY2021_CONSOL_CF_investing_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_financing_cash_flow_CUR_2021;LUCK_FY2021_CONSOL_CF_net_change_in_cash_CUR_2021;LUCK_FY2021_CONSOL_FP_inventory_CUR_2021;LUCK_FY2021_CONSOL_FP_trade_receivables_CUR_2021;LUCK_FY2021_CONSOL_FP_cash_and_cash_equivalents_CUR_2021;LUCK_FY2021_CONSOL_FP_current_assets_CUR_2021;LUCK_FY2021_CONSOL_FP_total_assets_CUR_2021",
    "supporting_pdf_refs_sample": "data/raw/psx/cement/LUCK/annual/FY2021.pdf#p236;data/raw/psx/cement/LUCK/annual/FY2021.pdf#p237;data/raw/psx/cement/LUCK/annual/FY2021.pdf#p239",
    "explanation": "Meets existing historical participation rule (consecutive usable years=5 \u2265 2) on Stage B.",
    "auto_promoted_globally": "no"
  }
]

## What was not done
- No threshold changes.
- No Phase 13/14 overwrite.
- No UI changes.
- No global company promotion beyond detector-specific overlay.
