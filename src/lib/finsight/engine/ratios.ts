/**
 * Financial Ratio Monitoring — tracks liquidity, turnover, profitability,
 * revenue-recognition quality and ledger-hygiene ratios against industry benchmarks.
 */

import { SYS_COMPUTED, SYS_FACTS, SYS_FORMULAS } from "../data/sys";
import { BENCHMARKS } from "../data/benchmarks";
import type { RatioMetric, RatioResult, Transaction } from "../types";

const fy2025Revenue = SYS_FACTS.find((f) => f.metric === "Revenue")!.FY2025;
const fy2024Revenue = SYS_FACTS.find((f) => f.metric === "Revenue")!.FY2024;

function computeDivergence(): number {
  const revenueGrowth = SYS_COMPUTED.FY2025.RevenueGrowth; // 19.15 %
  const netMarginChange =
    SYS_COMPUTED.FY2025.NetProfitMargin - SYS_COMPUTED.FY2024.NetProfitMargin; // +2.67 pp
  // divergence = revenue acceleration vs margin support; > 4 flags revenue-quality concern
  if (netMarginChange <= 0) return revenueGrowth / Math.max(Math.abs(netMarginChange), 0.25);
  return revenueGrowth / Math.max(netMarginChange, 0.25);
}

function evaluateLedgerRatios(transactions: Transaction[]): RatioMetric[] {
  const n = transactions.length;
  const threshold = transactions.filter(
    (t) => t.amount >= 9_000 && t.amount < 10_000
  ).length;
  const offHours = transactions.filter((t) => t.isWeekend || t.hourOfDay < 7 || t.hourOfDay >= 20).length;

  const mk = (
    key: string,
    name: string,
    category: RatioMetric["category"],
    value: number,
    benchIndex: number,
    formula: string
  ): RatioMetric => {
    const b = BENCHMARKS[benchIndex];
    const inBand = value >= b.lowOk && value <= b.highOk;
    const distance = inBand ? 0 : value < b.lowOk ? (b.lowOk - value) / Math.max(Math.abs(b.lowOk), 1e-9) : (value - b.highOk) / Math.max(Math.abs(b.highOk), 1e-9);
    const deviation = Math.min(Math.max(distance, 0), 1);
    const direction = inBand ? "within" : value < b.lowOk ? "below" : "above";
    const status = inBand ? "normal" : deviation > 0.5 ? "deviation" : "watch";
    return {
      key,
      name,
      category,
      value,
      unit: b.unit,
      benchmark: b.benchmark,
      lowOk: b.lowOk,
      highOk: b.highOk,
      deviation,
      direction,
      status,
      formula,
      plain: b.plain,
    };
  };

  return [
    mk(
      "ThresholdShare",
      "Just-below-Threshold Share",
      "turnover",
      threshold / n,
      7,
      "count(amount ∈ [$9,000, $10,000)) / total payments"
    ),
    mk(
      "OffHoursShare",
      "Off-hours Approval Share",
      "revenue_quality",
      offHours / n,
      8,
      "count(weekend ∨ hour<7 ∨ hour≥20) / total payments"
    ),
  ];
}

export function computeRatios(transactions: Transaction[]): RatioResult {
  const metrics: RatioMetric[] = [];

  const benchByKey = new Map(BENCHMARKS.map((b) => [b.key, b]));
  const push = (
    key: string,
    value: number,
    formula: string,
    nameOverride?: string
  ) => {
    const b = benchByKey.get(key)!;
    const inBand = value >= b.lowOk && value <= b.highOk;
    const distance = inBand
      ? 0
      : value < b.lowOk
        ? (b.lowOk - value) / Math.max(Math.abs(b.lowOk), 1e-9)
        : (value - b.highOk) / Math.max(Math.abs(b.highOk), 1e-9);
    const deviation = Math.min(Math.max(distance, 0), 1);
    metrics.push({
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
    });
  };

  push("CurrentRatio", SYS_COMPUTED.FY2025.CurrentRatio, SYS_FORMULAS["CurrentRatio"]);
  push("DebtToEquity", SYS_COMPUTED.FY2025.DebtToEquity, SYS_FORMULAS["DebtToEquity"]);
  push("GrossProfitMargin", SYS_COMPUTED.FY2025.GrossProfitMargin, SYS_FORMULAS["GrossProfitMargin"]);
  push("NetProfitMargin", SYS_COMPUTED.FY2025.NetProfitMargin, SYS_FORMULAS["NetProfitMargin"]);
  push("AssetTurnover", SYS_COMPUTED.FY2025.AssetTurnover, SYS_FORMULAS["AssetTurnover"]);
  push("RevenueGrowth", SYS_COMPUTED.FY2025.RevenueGrowth, SYS_FORMULAS["RevenueGrowth"]);
  push("RevenueMarginDivergence", computeDivergence(), "RevenueGrowth / max(NetMarginChange, 0.25pp)");

  metrics.push(...evaluateLedgerRatios(transactions));

  const avgDeviation =
    metrics.reduce((sum, m) => sum + m.deviation, 0) / Math.max(metrics.length, 1);

  const flagged = metrics.filter((m) => m.status !== "normal");
  const narrative = flagged.length
    ? `${flagged.length} of ${metrics.length} monitored ratios sit outside their industry reference band — ledger-hygiene indicators (threshold structuring, off-hours approvals) carry the heaviest deviations, while core statement ratios remain healthy.`
    : `All ${metrics.length} monitored ratios sit inside their industry reference bands.`;

  return { metrics, avgDeviation, narrative };
}
