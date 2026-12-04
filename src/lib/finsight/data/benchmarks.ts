/**
 * Industry benchmarks — U.S. IT-services sector, illustrative mid-cap reference ranges.
 * These drive the Financial Ratio Monitoring module. Values are reasonable sector
 * heuristics (not a market data feed) and are labelled as such in the UI.
 */

export interface Benchmark {
  key: string;
  name: string;
  category: "liquidity" | "turnover" | "profitability" | "revenue_quality" | "leverage";
  benchmark: number;
  lowOk: number;
  highOk: number;
  unit: "x" | "%" | "ratio";
  direction: "higher_ok" | "lower_ok" | "band";
  plain: string;
}

export const BENCHMARKS: Benchmark[] = [
  {
    key: "CurrentRatio",
    name: "Current Ratio",
    category: "liquidity",
    benchmark: 1.8,
    lowOk: 1.2,
    highOk: 2.8,
    unit: "x",
    direction: "band",
    plain: "Short-term bills the company can pay with assets it can convert to cash within a year. Above ~1.0 means bills are covered.",
  },
  {
    key: "DebtToEquity",
    name: "Debt-to-Equity",
    category: "leverage",
    benchmark: 0.9,
    lowOk: 0.4,
    highOk: 1.5,
    unit: "x",
    direction: "lower_ok",
    plain: "How much the company owes lenders for every dollar owners have invested. Lower means less pressure from debt repayments.",
  },
  {
    key: "GrossProfitMargin",
    name: "Gross Margin",
    category: "profitability",
    benchmark: 30.0,
    lowOk: 25.0,
    highOk: 38.0,
    unit: "%",
    direction: "band",
    plain: "Cents of profit kept from each revenue dollar after paying the direct cost of delivering services.",
  },
  {
    key: "NetProfitMargin",
    name: "Net Margin",
    category: "profitability",
    benchmark: 8.0,
    lowOk: 5.0,
    highOk: 14.0,
    unit: "%",
    direction: "band",
    plain: "Final profit per revenue dollar after ALL costs, interest and tax — the clearest single profitability read.",
  },
  {
    key: "AssetTurnover",
    name: "Asset Turnover",
    category: "turnover",
    benchmark: 1.1,
    lowOk: 0.7,
    highOk: 1.5,
    unit: "x",
    direction: "band",
    plain: "Revenue generated per dollar of assets. Low values can hint at inflated assets or idle capacity.",
  },
  {
    key: "RevenueGrowth",
    name: "Revenue Growth",
    category: "revenue_quality",
    benchmark: 12.0,
    lowOk: 5.0,
    highOk: 20.0,
    unit: "%",
    direction: "band",
    plain: "Year-over-year sales growth. Checked against margin moves to spot revenue pulled forward from future periods.",
  },
  {
    key: "RevenueMarginDivergence",
    name: "Revenue–Margin Divergence",
    category: "revenue_quality",
    benchmark: 1.0,
    lowOk: -2.0,
    highOk: 4.0,
    unit: "ratio",
    direction: "band",
    plain: "How much faster revenue grows versus profit. Large divergence is a classic early sign of revenue-recognition games.",
  },
  /* ---- structured-pipeline operational ratios (ledger hygiene) ---- */
  {
    key: "ThresholdShare",
    name: "Just-below-Threshold Share",
    category: "turnover",
    benchmark: 0.005,
    lowOk: 0,
    highOk: 0.02,
    unit: "ratio",
    direction: "lower_ok",
    plain: "Share of payments priced suspiciously just under a $10,000 approval limit — splitting one big buy into small approved ones.",
  },
  {
    key: "OffHoursShare",
    name: "Off-hours Approval Share",
    category: "revenue_quality",
    benchmark: 0.01,
    lowOk: 0,
    highOk: 0.05,
    unit: "ratio",
    direction: "lower_ok",
    plain: "Share of payments approved on weekends or late at night, when oversight is thin.",
  },
];

export const SECTOR_LABEL = "U.S. IT Services (illustrative mid-cap reference)";
