/**
 * Systems Limited (SYS) financial evidence — synced from finalized Mid-2 artifacts.
 * Source of truth: FinSight Final iteration/data/{clean,metrics,claims,verification,reference}
 * Working FY2024 figures are AR2025 restated comparatives unless fy2024Basis / dual-basis says otherwise.
 * Static snapshot generated_at (independent reference): 2026-12-05T13:57:51.424899+00:00
 * Do not treat generation closed-loop trust as independent verification.
 */

export const SYS_DATA_META = {
  sourceTree: "FinSight Final iteration/data",
  independentReferenceGeneratedAt: "2026-12-05T13:57:51.424899+00:00",
  generationVerificationFile: "verification/SYS_FY2025_verification.json",
  independentVerificationFile: "verification/SYS_FY2025_independent_verification.json",
  note: "Independent verification is the primary honesty regime; generation is closed-loop only.",
} as const;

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
  fy2024Basis?: string;
}

export const SYS_FACTS: SysFact[] = [
  { metric: "Revenue", FY2024: 67473021160.0, FY2025: 80391884594.0, unit: "PKR", evidenceId: "SYS-FY2025-Revenue", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss", fy2024Basis: "restated" },
  { metric: "CostOfRevenue", FY2024: 51315319855.0, FY2025: 57982619705.0, unit: "PKR", evidenceId: "SYS-FY2025-CostOfRevenue", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss", fy2024Basis: "restated" },
  { metric: "GrossProfit", FY2024: 16157701305.0, FY2025: 22409264889.0, unit: "PKR", evidenceId: "SYS-FY2025-GrossProfit", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss", fy2024Basis: "restated" },
  { metric: "NetIncome", FY2024: 7460012773.0, FY2025: 11040583934.0, unit: "PKR", evidenceId: "SYS-FY2025-NetIncome", source: "AR2025", pdfPage: 199, statement: "Consolidated Statement of Profit or Loss", fy2024Basis: "restated" },
  { metric: "CurrentAssets", FY2024: 41456141503.0, FY2025: 56255252387.0, unit: "PKR", evidenceId: "SYS-FY2025-CurrentAssets", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position", fy2024Basis: "restated" },
  { metric: "CurrentLiabilities", FY2024: 16513413806.0, FY2025: 20992408331.0, unit: "PKR", evidenceId: "SYS-FY2025-CurrentLiabilities", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position", fy2024Basis: "restated" },
  { metric: "TotalLiabilities", FY2024: 18816678736.0, FY2025: 26909749751.0, unit: "PKR", evidenceId: "SYS-FY2025-TotalLiabilities", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position", fy2024Basis: "restated" },
  { metric: "TotalEquity", FY2024: 38730665656.0, FY2025: 48578822517.0, unit: "PKR", evidenceId: "SYS-FY2025-TotalEquity", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position", fy2024Basis: "restated" },
  { metric: "TotalAssets", FY2024: 57547344392.0, FY2025: 75488572268.0, unit: "PKR", evidenceId: "SYS-FY2025-TotalAssets", source: "AR2025", pdfPage: 198, statement: "Consolidated Statement of Financial Position (derived)", fy2024Basis: "restated" },
];

/** Restated working metrics (AR2025 comparative for FY2024). */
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

/** Dual-basis FY2024 ratios: original (AR2024) vs restated (AR2025 comparative). */
export const SYS_DUAL_BASIS_FY2024 = {
  original: {
    GrossProfitMargin: 23.77,
    DebtToEquity: 0.48,
    CurrentRatio: 2.52,
  },
  restated: {
    GrossProfitMargin: 23.95,
    DebtToEquity: 0.49,
    CurrentRatio: 2.51,
  },
} as const;

/** Mid-2 formula strings. DebtToEquity = total liabilities / equity (not interest-bearing debt only). */
export const SYS_FORMULAS: Record<string, string> = {
  GrossProfitMargin: "GrossProfit / Revenue × 100",
  NetProfitMargin: "NetIncome / Revenue × 100",
  DebtToEquity: "TotalLiabilities / TotalEquity (not interest-bearing debt / equity)",
  CurrentRatio: "CurrentAssets / CurrentLiabilities",
  RevenueGrowth: "(FY2025 Revenue − FY2024 Revenue) / abs(FY2024 Revenue) × 100",
  AssetTurnover: "Revenue / TotalAssets",
};

/**
 * Mid-2 verified claims (generation closed-loop statuses + independent mode labels).
 * Trust dashboards should prefer independentStatus / verificationMode — do not imply
 * generation-only agreement equals fully independent audit.
 */
export const SYS_CLAIMS = [
  { claimId: "C001", metric: "Revenue", metricKey: "Revenue", claimedValue: 80.4, verifiedValue: 80.391884594, unit: "PKR_billion", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 80.4 PKR_billion agrees with cleaned Revenue 80.3919 PKR_billion within tolerance 0.05; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-REF-FY2025-Revenue", pdfPage: 199 },
  { claimId: "C002", metric: "Revenue growth", metricKey: "RevenueGrowth", claimedValue: 19.15, verifiedValue: 19.14670962096875, unit: "%", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 19.15 % agrees with computed RevenueGrowth 19.14670962 (rounded 19.15) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-RevenueGrowth", pdfPage: 199 },
  { claimId: "C003", metric: "Net profit margin", metricKey: "NetProfitMargin", claimedValue: 13.73, verifiedValue: 13.733455795641353, unit: "%", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 13.73 % agrees with computed NetProfitMargin 13.7334558 (rounded 13.73) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-NetProfitMargin", pdfPage: 199 },
  { claimId: "C004", metric: "Current ratio", metricKey: "CurrentRatio", claimedValue: 2.68, verifiedValue: 2.679790308000369, unit: "x", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 2.68 x agrees with computed CurrentRatio 2.679790308 (rounded 2.68) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-CurrentRatio", pdfPage: 198 },
  { claimId: "C005", metric: "Revenue", metricKey: "Revenue", claimedValue: 80.4, verifiedValue: 80.391884594, unit: "PKR_billion", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 80.4 PKR_billion agrees with cleaned Revenue 80.3919 PKR_billion within tolerance 0.05; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-REF-FY2025-Revenue", pdfPage: 199 },
  { claimId: "C006", metric: "Revenue", metricKey: "Revenue", claimedValue: 67.5, verifiedValue: 67.47302116, unit: "PKR_billion", period: "FY2024", valueBasis: "restated", status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "independent", reason: "Claim value_basis=restated differs from store primary basis=original; verifying against restated values; Claimed 67.5 PKR_billion agrees with cleaned Revenue [restated] 67.473 PKR_billion within tolerance 0.05", evidenceId: "SYS-REF-FY2024-Revenue", pdfPage: 199 },
  { claimId: "C007", metric: "Net income", metricKey: "NetIncome", claimedValue: 11.0, verifiedValue: 11.040583934, unit: "PKR_billion", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 11.0 PKR_billion agrees with cleaned NetIncome 11.0406 PKR_billion within tolerance 0.05; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-REF-FY2025-NetIncome", pdfPage: 199 },
  { claimId: "C008", metric: "Net income", metricKey: "NetIncome", claimedValue: 7.5, verifiedValue: 7.460012773, unit: "PKR_billion", period: "FY2024", valueBasis: "restated", status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "independent", reason: "Claim value_basis=restated differs from store primary basis=original; verifying against restated values; Claimed 7.5 PKR_billion agrees with cleaned NetIncome [restated] 7.46001 PKR_billion within tolerance 0.05", evidenceId: "SYS-REF-FY2024-NetIncome", pdfPage: 199 },
  { claimId: "C009", metric: "Gross profit margin", metricKey: "GrossProfitMargin", claimedValue: 27.88, verifiedValue: 27.875033658151736, unit: "%", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 27.88 % agrees with computed GrossProfitMargin 27.87503366 (rounded 27.88) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-GrossProfitMargin", pdfPage: 199 },
  { claimId: "C010", metric: "Debt-to-equity", metricKey: "DebtToEquity", claimedValue: 0.55, verifiedValue: 0.5539399342498065, unit: "x", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 0.55 x agrees with computed DebtToEquity 0.5539399342 (rounded 0.55) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-DebtToEquity", pdfPage: 198 },
  { claimId: "C011", metric: "Debt-to-equity", metricKey: "DebtToEquity", claimedValue: 0.49, verifiedValue: 0.48583411664356446, unit: "x", period: "FY2024", valueBasis: "restated", status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 0.49 x agrees with computed DebtToEquity [restated] 0.4858341166 (rounded 0.49) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2024-DebtToEquity", pdfPage: 198 },
  { claimId: "C012", metric: "Current ratio", metricKey: "CurrentRatio", claimedValue: 2.68, verifiedValue: 2.679790308000369, unit: "x", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 2.68 x agrees with computed CurrentRatio 2.679790308 (rounded 2.68) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-CurrentRatio", pdfPage: 198 },
  { claimId: "C013", metric: "Current ratio", metricKey: "CurrentRatio", claimedValue: 2.51, verifiedValue: 2.5104525321067945, unit: "x", period: "FY2024", valueBasis: "restated", status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 2.51 x agrees with computed CurrentRatio [restated] 2.510452532 (rounded 2.51) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2024-CurrentRatio", pdfPage: 198 },
  { claimId: "C014", metric: "Gross profit margin", metricKey: "GrossProfitMargin", claimedValue: 27.88, verifiedValue: 27.875033658151736, unit: "%", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 27.88 % agrees with computed GrossProfitMargin 27.87503366 (rounded 27.88) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-GrossProfitMargin", pdfPage: 199 },
  { claimId: "C015", metric: "Gross profit margin", metricKey: "GrossProfitMargin", claimedValue: 23.95, verifiedValue: 23.94690652236388, unit: "%", period: "FY2024", valueBasis: "restated", status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 23.95 % agrees with computed GrossProfitMargin [restated] 23.94690652 (rounded 23.95) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2024-GrossProfitMargin", pdfPage: 199 },
  { claimId: "C016", metric: "Net profit margin", metricKey: "NetProfitMargin", claimedValue: 13.73, verifiedValue: 13.733455795641353, unit: "%", period: "FY2025", valueBasis: null, status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 13.73 % agrees with computed NetProfitMargin 13.7334558 (rounded 13.73) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2025-NetProfitMargin", pdfPage: 199 },
  { claimId: "C017", metric: "Net profit margin", metricKey: "NetProfitMargin", claimedValue: 11.06, verifiedValue: 11.056289824802622, unit: "%", period: "FY2024", valueBasis: "restated", status: "Supported", generationStatus: "Supported", independentStatus: "Supported", verificationMode: "limited_independence", reason: "Claimed 11.06 % agrees with computed NetProfitMargin [restated] 11.05628982 (rounded 11.06) within tolerance 0.005; NOTE: limited independence \u2014 reference evidence is not fully separate from the generation filing family for this claim", evidenceId: "SYS-FY2024-NetProfitMargin", pdfPage: 199 },
] as const;

export const SYS_VERIFICATION_SUMMARIES = {
  generation: {"total_claims": 17, "supported": 17, "contradicted": 0, "unverifiable": 0, "temporal_flags": 0, "logical_issues": 0},
  independent: {"total_claims": 17, "supported": 17, "contradicted": 0, "unverifiable": 0, "temporal_flags": 0, "logical_issues": 0},
} as const;

export const SYS_INTEGRITY = {
  FY2024: { grossProfitCheck: true, balanceSheetCheck: true },
  FY2025: { grossProfitCheck: true, balanceSheetCheck: true },
  restatement: {
    fields: [
    { period: "FY2024", metric: "CostOfRevenue", restated: 51315319855.0, original: 51437339563.0, delta: 122019708.0 },
    { period: "FY2024", metric: "GrossProfit", restated: 16157701305.0, original: 16035681597.0, delta: -122019708.0 },
    { period: "FY2024", metric: "CurrentAssets", restated: 41456141503.0, original: 41359569532.0, delta: -96571971.0 },
    { period: "FY2024", metric: "CurrentLiabilities", restated: 16513413806.0, original: 16416841835.0, delta: -96571971.0 },
    { period: "FY2024", metric: "TotalLiabilities", restated: 18816678736.0, original: 18720106765.0, delta: -96571971.0 }
    ],
    decision:
      "Use AR2025 restated FY2024 figures as the working dataset; keep AR2024 originals for independent dual-basis ratios and the five documented restatement differences.",
  },
} as const;
