# Financial Interpretation Rules

Rules fire only when Phase 5 provides an eligible anomaly with observed values. Implications are **potential**, never proven causes.

## Categories implemented

| Category | Typical triggers |
|---|---|
| LIQUIDITY_CASH_FLOW_PRESSURE | OCF↓, cash↓, CL↑, CA↓ |
| LIQUIDITY_POSITION_RELIEF | OCF↑, cash↑, CL↓ |
| PROFITABILITY_MARGIN_PRESSURE | GP↓, OP↓, PAT↓ |
| PROFITABILITY_POSITION_RELIEF | GP↑, OP↑, PAT↑, revenue↑, COS↓, admin↓ |
| LEVERAGE_DEBT_EXPOSURE | STB↑, LTB↑, finance_cost↑ |
| LEVERAGE_EXPOSURE_RELIEF | STB↓, LTB↓, finance_cost↓ |
| WORKING_CAPITAL_PRESSURE | CA↑, AR↓ (release/absorption nuance), inventory↓ |
| RECEIVABLES_COLLECTION_RISK | trade_receivables↑ |
| INVENTORY_ACCUMULATION_TURNOVER | inventory↑ (+ stronger wording if same-year revenue↓) |
| REVENUE_DETERIORATION | revenue↓ |
| OPERATING_COST_PRESSURE | COS↑, administrative_expenses↑ |
| INSUFFICIENT_EVIDENCE | Phase 5 insufficient / missing values |
| NO_APPLICABLE_IMPACT_RULE | Unmapped metric×direction (none in current Tier A set) |

## Directionality

Increase is not always adverse (e.g. revenue↑, OCF↑). Decrease is not always favorable (e.g. revenue↓, cash↓).

## Context rule

`IMP_INV_INC_REV_DEC_V1` fires when inventory↑ and a same company-year Phase 5 explanation shows revenue↓. Generic inventory↑ is suppressed for that category to avoid double-counting.
