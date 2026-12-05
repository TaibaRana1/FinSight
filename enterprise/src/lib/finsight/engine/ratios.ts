/**
 * Financial Ratio Monitoring — mode-aware.
 *
 * Demo / planted: Systems Limited statement ratios (SYS_COMPUTED) + ledger-hygiene metrics.
 * Ledger: ONLY metrics derivable from uploaded Transaction rows. Never imports SYS_COMPUTED.
 * Statement ratios (current ratio, D/E, margins, …) require financial statements and are
 * listed as unavailable in ledger mode — they are not invented from the payment ledger.
 */

import { SYS_COMPUTED, SYS_FORMULAS } from "../data/sys";
import { BENCHMARKS } from "../data/benchmarks";
import type {
  GraphSourceMode,
  LedgerMetricSummary,
  RatioMetric,
  RatioResult,
  Transaction,
  UnavailableStatementRatio,
} from "../types";

export const STATEMENT_RATIO_REQUIREMENTS: UnavailableStatementRatio[] = [
  {
    key: "CurrentRatio",
    name: "Current Ratio",
    reason: "Not available — financial statements required.",
  },
  {
    key: "DebtToEquity",
    name: "Debt-to-Equity",
    reason: "Not available — financial statements required.",
  },
  {
    key: "GrossProfitMargin",
    name: "Gross Margin",
    reason: "Not available — financial statements required.",
  },
  {
    key: "NetProfitMargin",
    name: "Net Margin",
    reason: "Not available — financial statements required.",
  },
  {
    key: "AssetTurnover",
    name: "Asset Turnover",
    reason: "Not available — financial statements required.",
  },
  {
    key: "RevenueGrowth",
    name: "Revenue Growth",
    reason: "Not available — financial statements required.",
  },
  {
    key: "RevenueMarginDivergence",
    name: "Revenue–Margin Divergence",
    reason: "Not available — financial statements required.",
  },
];

function computeDivergence(): number {
  const revenueGrowth = SYS_COMPUTED.FY2025.RevenueGrowth;
  const netMarginChange =
    SYS_COMPUTED.FY2025.NetProfitMargin - SYS_COMPUTED.FY2024.NetProfitMargin;
  if (netMarginChange <= 0) return revenueGrowth / Math.max(Math.abs(netMarginChange), 0.25);
  return revenueGrowth / Math.max(netMarginChange, 0.25);
}

function metricFromBenchmark(
  key: string,
  value: number,
  formula: string,
  nameOverride?: string
): RatioMetric {
  const b = BENCHMARKS.find((x) => x.key === key);
  if (!b) {
    throw new Error(`Missing benchmark for ratio key ${key}`);
  }
  const inBand = value >= b.lowOk && value <= b.highOk;
  const distance = inBand
    ? 0
    : value < b.lowOk
      ? (b.lowOk - value) / Math.max(Math.abs(b.lowOk), 1e-9)
      : (value - b.highOk) / Math.max(Math.abs(b.highOk), 1e-9);
  const deviation = Math.min(Math.max(distance, 0), 1);
  return {
    key,
    name: nameOverride ?? b.name,
    category: b.category,
    value,
    unit: b.unit,
    benchmark: b.benchmark,
    lowOk: b.lowOk,
    highOk: b.highOk,
    deviation,
    direction: inBand ? "within" : value < b.lowOk ? "below" : "above",
    status: inBand ? "normal" : deviation > 0.5 ? "deviation" : "watch",
    formula,
    plain: b.plain,
  };
}

/** Same-vendor / same-amount pairs within 7 days (matches agent duplicate probe). */
export function countDuplicatePairs(transactions: Transaction[]): {
  pairCount: number;
  involvedIds: Set<string>;
} {
  const involvedIds = new Set<string>();
  let pairCount = 0;
  for (let i = 0; i < transactions.length; i++) {
    for (let j = i + 1; j < transactions.length; j++) {
      const t1 = transactions[i];
      const t2 = transactions[j];
      if (t1.vendorId !== t2.vendorId || t1.amount !== t2.amount) continue;
      const days =
        Math.abs(new Date(t1.date).getTime() - new Date(t2.date).getTime()) / 86_400_000;
      if (days <= 7 && days > 0) {
        pairCount += 1;
        involvedIds.add(t1.id);
        involvedIds.add(t2.id);
      }
    }
  }
  return { pairCount, involvedIds };
}

export function buildLedgerSummary(transactions: Transaction[]): LedgerMetricSummary {
  const n = transactions.length;
  const totalOutgoingAmount = transactions.reduce((s, t) => s + (Number.isFinite(t.amount) ? t.amount : 0), 0);
  const offHoursCount = transactions.filter(
    (t) => t.isWeekend || t.hourOfDay < 7 || t.hourOfDay >= 20
  ).length;
  const thresholdBandCount = transactions.filter(
    (t) => t.amount >= 9_000 && t.amount < 10_000
  ).length;
  const { pairCount, involvedIds } = countDuplicatePairs(transactions);
  return {
    transactionCount: n,
    totalOutgoingAmount,
    totalIncomingAmount: 0,
    incomingAvailable: false,
    averageTransactionValue: n > 0 ? totalOutgoingAmount / n : 0,
    duplicatePairCount: pairCount,
    duplicateRate: n > 0 ? involvedIds.size / n : 0,
    offHoursCount,
    offHoursShare: n > 0 ? offHoursCount / n : 0,
    thresholdBandCount,
    thresholdShare: n > 0 ? thresholdBandCount / n : 0,
  };
}

function evaluateLedgerHygieneMetrics(transactions: Transaction[]): RatioMetric[] {
  const n = transactions.length;
  if (n === 0) return [];
  const summary = buildLedgerSummary(transactions);
  return [
    metricFromBenchmark(
      "ThresholdShare",
      summary.thresholdShare,
      "count(amount ∈ [$9,000, $10,000)) / total payments"
    ),
    metricFromBenchmark(
      "OffHoursShare",
      summary.offHoursShare,
      "count(weekend ∨ hour<7 ∨ hour≥20) / total payments"
    ),
  ];
}

function demoStatementMetrics(): RatioMetric[] {
  return [
    metricFromBenchmark("CurrentRatio", SYS_COMPUTED.FY2025.CurrentRatio, SYS_FORMULAS["CurrentRatio"]),
    metricFromBenchmark("DebtToEquity", SYS_COMPUTED.FY2025.DebtToEquity, SYS_FORMULAS["DebtToEquity"]),
    metricFromBenchmark(
      "GrossProfitMargin",
      SYS_COMPUTED.FY2025.GrossProfitMargin,
      SYS_FORMULAS["GrossProfitMargin"]
    ),
    metricFromBenchmark(
      "NetProfitMargin",
      SYS_COMPUTED.FY2025.NetProfitMargin,
      SYS_FORMULAS["NetProfitMargin"]
    ),
    metricFromBenchmark("AssetTurnover", SYS_COMPUTED.FY2025.AssetTurnover, SYS_FORMULAS["AssetTurnover"]),
    metricFromBenchmark("RevenueGrowth", SYS_COMPUTED.FY2025.RevenueGrowth, SYS_FORMULAS["RevenueGrowth"]),
    metricFromBenchmark(
      "RevenueMarginDivergence",
      computeDivergence(),
      "RevenueGrowth / max(NetMarginChange, 0.25pp)"
    ),
  ];
}

function avgDeviationOf(metrics: RatioMetric[]): number {
  if (metrics.length === 0) return 0;
  return metrics.reduce((sum, m) => sum + m.deviation, 0) / metrics.length;
}

/**
 * @param transactions Active corpus for this run (planted or uploaded).
 * @param mode planted → SYS statement ratios + hygiene; ledger → hygiene only (never SYS).
 */
export function computeRatios(
  transactions: Transaction[],
  mode: GraphSourceMode = "planted"
): RatioResult {
  const txs = Array.isArray(transactions) ? transactions : [];
  const ledgerSummary = buildLedgerSummary(txs);

  if (mode === "ledger") {
    const metrics = evaluateLedgerHygieneMetrics(txs);
    if (txs.length === 0 || metrics.length === 0) {
      return {
        metrics: [],
        avgDeviation: 0,
        narrative:
          "No ledger-derived hygiene metrics available. Statement ratios are not calculated from a payment ledger alone.",
        scope: "unavailable",
        unavailableStatementRatios: [...STATEMENT_RATIO_REQUIREMENTS],
        ledgerSummary,
      };
    }
    const flagged = metrics.filter((m) => m.status !== "normal");
    const narrative = flagged.length
      ? `${flagged.length} of ${metrics.length} ledger-hygiene indicators sit outside their reference band. Balance-sheet and income-statement ratios are not available without financial statements — Systems Limited statement figures were not used.`
      : `All ${metrics.length} ledger-hygiene indicators sit inside their reference bands. Statement ratios (liquidity, leverage, margins, growth) require financial statements and were not computed.`;

    return {
      metrics,
      avgDeviation: avgDeviationOf(metrics),
      narrative,
      scope: "ledger_hygiene",
      unavailableStatementRatios: [...STATEMENT_RATIO_REQUIREMENTS],
      ledgerSummary,
    };
  }

  /* ---- Demo / planted ---- */
  const metrics = [...demoStatementMetrics(), ...evaluateLedgerHygieneMetrics(txs)];
  const flagged = metrics.filter((m) => m.status !== "normal");
  const narrative = flagged.length
    ? `${flagged.length} of ${metrics.length} monitored ratios sit outside their industry reference band — ledger-hygiene indicators (threshold structuring, off-hours approvals) carry the heaviest deviations, while core statement ratios remain healthy.`
    : `All ${metrics.length} monitored ratios sit inside their industry reference bands.`;

  return {
    metrics,
    avgDeviation: avgDeviationOf(metrics),
    narrative,
    scope: "statement_and_ledger",
    unavailableStatementRatios: [],
    ledgerSummary,
  };
}
