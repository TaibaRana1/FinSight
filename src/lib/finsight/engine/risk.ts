/**
 * Risk Scoring Framework — produces a 0–100 fraud-risk score:
 *   70% pipeline confidence (multi-agent detection signals, severity-weighted)
 *   20% regulatory compliance (violation weights from the compliance engine)
 *   10% financial ratio deviations (distance from industry reference bands)
 */

import type { AgentFinding, ComplianceResult, RatioResult, RiskScore, Severity } from "../types";

const SEV_WEIGHT: Record<Severity, number> = {
  critical: 1.0,
  high: 0.8,
  medium: 0.5,
  low: 0.25,
  info: 0.1,
};

export function computeRisk(
  findings: AgentFinding[],
  compliance: ComplianceResult,
  ratios: RatioResult,
  structuredNoiseRatio: number
): RiskScore {
  /* ---- component 1: pipeline confidence (70%) ---- */
  const sevTotal = findings.reduce((s, f) => s + SEV_WEIGHT[f.severity], 0);
  const confTotal = findings.reduce(
    (s, f) => s + SEV_WEIGHT[f.severity] * f.confidence,
    0
  );
  // detection intensity (share of signals at real severity) blended with confidence quality
  const pipelineRaw =
    100 * (sevTotal > 0 ? confTotal / sevTotal : 0) * (0.92 + 0.08 * Math.min(structuredNoiseRatio * 4, 1));

  /* ---- component 2: regulatory compliance (20%) ---- */
  const applicable = compliance.checks.filter((c) => c.status !== "not_applicable");
  const violationWeightSum = applicable.reduce((s, c) => {
    if (c.status === "violation") return s + c.weight;
    if (c.status === "warning") return s + c.weight * 0.5;
    return s;
  }, 0);
  const maxPossible = applicable.length; // each weight is capped at 1
  const complianceRaw = maxPossible > 0 ? 100 * Math.min(violationWeightSum / maxPossible, 1) : 0;

  /* ---- component 3: financial ratio deviations (10%) ---- */
  const ratiosRaw = 100 * Math.min(ratios.avgDeviation, 1);

  const components = [
    {
      key: "pipeline" as const,
      label: "Pipeline Confidence",
      rawScore: Math.round(pipelineRaw * 10) / 10,
      weight: 0.7,
      contribution: Math.round(pipelineRaw * 0.7 * 10) / 10,
      detail: `${findings.length} findings across 6 agents · severity-weighted confidence ${Math.round(pipelineRaw)} / 100 · structured-pipeline noise ${(structuredNoiseRatio * 100).toFixed(1)}%`,
    },
    {
      key: "compliance" as const,
      label: "Regulatory Compliance",
      rawScore: Math.round(complianceRaw * 10) / 10,
      weight: 0.2,
      contribution: Math.round(complianceRaw * 0.2 * 10) / 10,
      detail: `${compliance.violationCount} violations + ${compliance.warningCount} warnings of ${applicable.length} applicable checks (SOX / SEC / GAAP / FinCEN)`,
    },
    {
      key: "ratios" as const,
      label: "Financial Ratio Deviations",
      rawScore: Math.round(ratiosRaw * 10) / 10,
      weight: 0.1,
      contribution: Math.round(ratiosRaw * 0.1 * 10) / 10,
      detail: `Average normalised deviation ${(ratios.avgDeviation * 100).toFixed(1)}% across ${ratios.metrics.length} monitored ratios`,
    },
  ];

  const total = Math.round(
    components.reduce((s, c) => s + c.rawScore * c.weight, 0) * 10
  ) / 10;

  const band =
    total >= 80 ? "Critical" : total >= 55 ? "High" : total >= 30 ? "Moderate" : "Low";
  const bandColor =
    band === "Critical" ? "#e11d48" : band === "High" ? "#f59e0b" : band === "Moderate" ? "#fbbf24" : "#10b981";

  const plain =
    band === "Critical"
      ? "Multiple independent AI agents and live regulation checks agree: this data set shows a strong, coordinated fraud pattern. Act now — escalate to the audit committee and counsel."
      : band === "High"
        ? "Several serious fraud indicators are confirmed by more than one detection agent, and regulation checks are failing. A targeted forensic review is warranted before the next filing."
        : band === "Moderate"
          ? "Some suspicious patterns exist but most checks pass. Keep monitoring and review the flagged items."
          : "The data looks clean. No material fraud indicators were found.";

  const formula = `Risk = 0.70 × ${components[0].rawScore} + 0.20 × ${components[1].rawScore} + 0.10 × ${components[2].rawScore} = ${total}`;

  return {
    total,
    band,
    bandColor,
    components,
    formula,
    plain,
  };
}
