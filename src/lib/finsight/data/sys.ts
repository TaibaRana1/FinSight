/**
 * Systems Limited (SYS) financial evidence — ported from the FinSight iteration-3 package.
 * Source: data/clean/SYS_cleaned.json + data/metrics/SYS_metrics.json + data/verification/SYS_FY2025_verification.json
 * All figures are consolidated, annual, PKR, taken from Annual Report 2025 (FY2025) and
 * the AR2025 restated comparative column (FY2024), cross-checked against AR2024 originals.
 */

export const SYS_ENTITY = {
  entity: "SYS",
  name: "Systems Limited",
  exchange: "PSX",
  currency: "PKR",
  basis: "consolidated",
  periodKind: "annual",
} as const;

export interface SysFact {
  metric: string;
  FY2024: number;
  FY2025: number;
  unit: string;
  evidenceId: string;
  source: string;
  pdfPage: number;
  statement: string;
}

export const SYS_FACTS: SysFact[] = [
  { metric: "Revenue", FY2024: 67_473_021_160, FY2025: 80_391_884_594, unit: "PKR", evidenceId: "SYS-FY2025-Revenue", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss" },
  { metric: "CostOfRevenue", FY2024: 51_315_319_855, FY2025: 57_982_619_705, unit: "PKR", evidenceId: "SYS-FY2025-CostOfRevenue", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss" },
  { metric: "GrossProfit", FY2024: 16_157_701_305, FY2025: 22_409_264_889, unit: "PKR", evidenceId: "SYS-FY2025-GrossProfit", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss" },
  { metric: "NetIncome", FY2024: 7_460_012_773, FY2025: 11_040_583_934, unit: "PKR", evidenceId: "SYS-FY2025-NetIncome", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss" },
  { metric: "CurrentAssets", FY2024: 41_456_141_503, FY2025: 56_255_252_387, unit: "PKR", evidenceId: "SYS-FY2025-CurrentAssets", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position" },
  { metric: "CurrentLiabilities", FY2024: 16_513_413_806, FY2025: 20_992_408_331, unit: "PKR", evidenceId: "SYS-FY2025-CurrentLiabilities", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position" },
  { metric: "TotalLiabilities", FY2024: 18_816_678_736, FY2025: 26_909_749_751, unit: "PKR", evidenceId: "SYS-FY2025-TotalLiabilities", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position" },
  { metric: "TotalEquity", FY2024: 38_730_665_656, FY2025: 48_578_822_517, unit: "PKR", evidenceId: "SYS-FY2025-TotalEquity", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position" },
  { metric: "TotalAssets", FY2024: 57_547_344_392, FY2025: 75_488_572_268, unit: "PKR", evidenceId: "SYS-FY2025-TotalAssets", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position (derived)" },
];

/** Computed metrics exactly as in the iteration-3 metrics module (2-dp rounding). */
export const SYS_COMPUTED = {
  FY2024: {
    GrossProfitMargin: 23.95,
    NetProfitMargin: 11.06,
    DebtToEquity: 0.49,
    CurrentRatio: 2.51,
    AssetTurnover: 1.17,
  },
  FY2025: {
    GrossProfitMargin: 27.88,
    NetProfitMargin: 13.73,
    DebtToEquity: 0.55,
    CurrentRatio: 2.68,
    RevenueGrowth: 19.15,
    AssetTurnover: 1.06,
  },
} as const;

export const SYS_FORMULAS: Record<string, string> = {
  GrossProfitMargin: "GrossProfit / Revenue × 100",
  NetProfitMargin: "NetIncome / Revenue × 100",
  DebtToEquity: "TotalLiabilities / TotalEquity",
  CurrentRatio: "CurrentAssets / CurrentLiabilities",
  RevenueGrowth: "(FY2025 Revenue − FY2024 Revenue) / FY2024 Revenue × 100",
  AssetTurnover: "Revenue / TotalAssets",
};

/**
 * The 13 claims extracted from the generated FY2025 report in iteration 2/3,
 * with the official verification verdicts (all Supported — trust score 100%).
 */
export const SYS_CLAIMS = [
  { claimId: "C001", metric: "Revenue", metricKey: "Revenue", claimedValue: 80.4, verifiedValue: 80.391884594, unit: "PKR_billion", period: "FY2025", status: "Supported", reason: "Claimed 80.4 PKR_billion agrees with cleaned Revenue 80.3919 PKR_billion within tolerance 0.05", evidenceId: "SYS-FY2025-Revenue", pdfPage: 199 },
  { claimId: "C002", metric: "Revenue", metricKey: "Revenue", claimedValue: 67.5, verifiedValue: 67.47302116, unit: "PKR_billion", period: "FY2024", status: "Supported", reason: "Claimed 67.5 PKR_billion agrees with cleaned Revenue 67.473 PKR_billion within tolerance 0.05", evidenceId: "SYS-FY2024-Revenue", pdfPage: 199 },
  { claimId: "C003", metric: "Revenue growth", metricKey: "RevenueGrowth", claimedValue: 19.15, verifiedValue: 19.14670962096875, unit: "%", period: "FY2025", status: "Supported", reason: "Claimed 19.15 % agrees with computed RevenueGrowth 19.1467 (rounded 19.15) within tolerance 0.005", evidenceId: "SYS-FY2025-RevenueGrowth", pdfPage: 199 },
  { claimId: "C004", metric: "Gross profit margin", metricKey: "GrossProfitMargin", claimedValue: 27.88, verifiedValue: 27.875033658151736, unit: "%", period: "FY2025", status: "Supported", reason: "Claimed 27.88 % agrees with computed GrossProfitMargin 27.875 (rounded 27.88) within tolerance 0.005", evidenceId: "SYS-FY2025-GrossProfitMargin", pdfPage: 199 },
  { claimId: "C005", metric: "Gross profit margin", metricKey: "GrossProfitMargin", claimedValue: 23.95, verifiedValue: 23.94690652236388, unit: "%", period: "FY2024", status: "Supported", reason: "Claimed 23.95 % agrees with computed GrossProfitMargin 23.9469 (rounded 23.95) within tolerance 0.005", evidenceId: "SYS-FY2024-GrossProfitMargin", pdfPage: 199 },
  { claimId: "C006", metric: "Net profit margin", metricKey: "NetProfitMargin", claimedValue: 13.73, verifiedValue: 13.733455795641353, unit: "%", period: "FY2025", status: "Supported", reason: "Claimed 13.73 % agrees with computed NetProfitMargin 13.7334 (rounded 13.73) within tolerance 0.005", evidenceId: "SYS-FY2025-NetProfitMargin", pdfPage: 199 },
  { claimId: "C007", metric: "Net profit margin", metricKey: "NetProfitMargin", claimedValue: 11.06, verifiedValue: 11.056289824802622, unit: "%", period: "FY2024", status: "Supported", reason: "Claimed 11.06 % agrees with computed NetProfitMargin 11.0562 (rounded 11.06) within tolerance 0.005", evidenceId: "SYS-FY2024-NetProfitMargin", pdfPage: 199 },
  { claimId: "C008", metric: "Net income", metricKey: "NetIncome", claimedValue: 11.0, verifiedValue: 11.040583934, unit: "PKR_billion", period: "FY2025", status: "Supported", reason: "Claimed 11.0 PKR_billion agrees with cleaned NetIncome 11.0406 PKR_billion within tolerance 0.05", evidenceId: "SYS-FY2025-NetIncome", pdfPage: 199 },
  { claimId: "C009", metric: "Net income", metricKey: "NetIncome", claimedValue: 7.5, verifiedValue: 7.460012773, unit: "PKR_billion", period: "FY2024", status: "Supported", reason: "Claimed 7.5 PKR_billion agrees with cleaned NetIncome 7.4600 PKR_billion within tolerance 0.05", evidenceId: "SYS-FY2024-NetIncome", pdfPage: 199 },
  { claimId: "C010", metric: "Debt-to-equity", metricKey: "DebtToEquity", claimedValue: 0.55, verifiedValue: 0.5539399342498065, unit: "x", period: "FY2025", status: "Supported", reason: "Claimed 0.55 x agrees with computed DebtToEquity 0.5539 (rounded 0.55) within tolerance 0.005", evidenceId: "SYS-FY2025-DebtToEquity", pdfPage: 198 },
  { claimId: "C011", metric: "Debt-to-equity", metricKey: "DebtToEquity", claimedValue: 0.49, verifiedValue: 0.48583411664356446, unit: "x", period: "FY2024", status: "Supported", reason: "Claimed 0.49 x agrees with computed DebtToEquity 0.4858 (rounded 0.49) within tolerance 0.005", evidenceId: "SYS-FY2024-DebtToEquity", pdfPage: 198 },
  { claimId: "C012", metric: "Current ratio", metricKey: "CurrentRatio", claimedValue: 2.68, verifiedValue: 2.679790308000369, unit: "x", period: "FY2025", status: "Supported", reason: "Claimed 2.68 x agrees with computed CurrentRatio 2.6797 (rounded 2.68) within tolerance 0.005", evidenceId: "SYS-FY2025-CurrentRatio", pdfPage: 198 },
  { claimId: "C013", metric: "Current ratio", metricKey: "CurrentRatio", claimedValue: 2.51, verifiedValue: 2.5104525321067945, unit: "x", period: "FY2024", status: "Supported", reason: "Claimed 2.51 x agrees with computed CurrentRatio 2.5104 (rounded 2.51) within tolerance 0.005", evidenceId: "SYS-FY2024-CurrentRatio", pdfPage: 198 },
] as const;

export const SYS_INTEGRITY = {
  FY2024: { grossProfitCheck: true, balanceSheetCheck: true },
  FY2025: { grossProfitCheck: true, balanceSheetCheck: true },
  restatement: {
    field: "CostOfRevenue / GrossProfit / CurrentAssets / CurrentLiabilities / TotalLiabilities",
    ar2024Original: 51_437_339_563,
    ar2025Restated: 51_315_319_855,
    delta: -122_019_708,
    decision: "Use AR2025 restated FY2024 figures as the working dataset (documented in iteration-3 data lineage).",
  },
} as const;
