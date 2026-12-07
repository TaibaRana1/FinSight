/**
 * Risk Scoring Framework — produces a 0–100 fraud-risk score:
 *   70% pipeline intensity (independent findings × severity × confidence × corroboration + uncovered structured residual)
 *   20% regulatory compliance (violation weights from the compliance engine)
 *   10% financial ratio deviations (distance from industry reference bands)
 *
 * Pipeline redesign notes:
 * - Finding *count* matters via evidence-grouped independent mass + diminishing returns.
 * - Duplicate / shared-evidence findings do not each count as a full independent event.
 * - Confirmed cross-validated alerts boost corroboration (DBSCAN medium noise alone does not confirm).
 * - DBSCAN density-outlier findings contribute through the finding mass; noiseRatio is only used
 *   for *uncovered* residual noise, with sample-size damping (avoids double-counting and tiny-ledger spikes).
 */

import { DBSCAN_OUTLIER_FRAUD_TYPE } from "./agents";
import type {
  AgentFinding,
  ComplianceResult,
  CrossValidationResult,
  RatioResult,
  RiskBreakdown,
  RiskScore,
  Severity,
} from "../types";

const SEV_WEIGHT: Record<Severity, number> = {
  critical: 1.0,
  high: 0.8,
  medium: 0.5,
  low: 0.25,
  info: 0.1,
};

/** Outer blend — preserved from the original framework. */
export const RISK_WEIGHTS = {
  pipeline: 0.7,
  compliance: 0.2,
  ratios: 0.1,
} as const;

/**
 * Inner pipeline blend (sums to 1).
 * Intensity carries volume+severity+confidence after evidence dedupe.
 * Corroboration rewards multi-agent confirmed alerts.
 * Structured residual covers DBSCAN noise not already represented as findings.
 */
export const PIPELINE_BLEND = {
  intensity: 0.55,
  corroboration: 0.25,
  structured: 0.2,
} as const;

/** Mass scale for diminishing returns: Intensity = 100 * (1 - e^(-mass / TAU)). */
export const INTENSITY_TAU = 2.8;

/** Within an evidence-sharing group, secondary findings keep this fraction of their unit mass. */
export const WITHIN_GROUP_DIMINISH = 0.25;

/** Confirmed-alert multiplier applied to a group's unit mass. */
export const CORROB_GROUP_BOOST = 1.35;

/** Pending (single-agent high/critical) mild boost. */
export const PENDING_GROUP_BOOST = 1.1;

/** Confirmed alerts needed to saturate the corroboration term. */
export const CORROB_SATURATION = 3;

/** Point-count below which structured residual is linearly damped. */
export const STRUCTURED_SAMPLE_FLOOR = 15;

/** Cap on residual noise ratio before sample damping (limits tiny-ledger extremes). */
export const STRUCTURED_RATIO_CAP = 0.35;

export type StructuredRiskInput = {
  noiseCount: number;
  pointCount: number;
  /** Optional; derived as noiseCount/pointCount when omitted. */
  noiseRatio?: number;
};

export type ComputeRiskOptions = {
  crossValidation?: CrossValidationResult;
  structured?: StructuredRiskInput;
  /**
   * @deprecated Prefer `structured.noiseRatio`. Kept so older call sites that
   * passed a bare noise ratio as the 4th argument still type-check via overload usage.
   */
};

function round1(n: number): number {
  return Math.round(n * 10) / 10;
}

function clamp01(n: number): number {
  if (!Number.isFinite(n)) return 0;
  return Math.min(1, Math.max(0, n));
}

function clamp100(n: number): number {
  if (!Number.isFinite(n)) return 0;
  return Math.min(100, Math.max(0, n));
}

/* ----------------------- evidence independence grouping --------------------- */

function groupFindingsBySharedEvidence(findings: AgentFinding[]): AgentFinding[][] {
  if (findings.length === 0) return [];

  const parent = new Map<string, string>();
  const find = (x: string): string => {
    const p = parent.get(x) ?? x;
    if (p === x) return x;
    const root = find(p);
    parent.set(x, root);
    return root;
  };
  const union = (a: string, b: string) => {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) parent.set(ra, rb);
  };

  for (const f of findings) parent.set(f.id, f.id);

  for (let i = 0; i < findings.length; i++) {
    for (let j = i + 1; j < findings.length; j++) {
      const a = new Set(findings[i].evidenceRefs);
      if (findings[j].evidenceRefs.some((ev) => a.has(ev))) {
        union(findings[i].id, findings[j].id);
      }
    }
  }

  const groups = new Map<string, AgentFinding[]>();
  for (const f of findings) {
    const root = find(f.id);
    const list = groups.get(root) ?? [];
    list.push(f);
    groups.set(root, list);
  }
  return [...groups.values()];
}

function findingUnit(f: AgentFinding): number {
  return SEV_WEIGHT[f.severity] * clamp01(f.confidence);
}

/**
 * Within-group mass: strongest unit fully counted; additional shared-evidence
 * findings add only a diminished fraction (duplicate evidence must not inflate).
 */
function groupMass(group: AgentFinding[], boost: number): number {
  const units = group.map(findingUnit).sort((a, b) => b - a);
  if (units.length === 0) return 0;
  let mass = units[0];
  for (let i = 1; i < units.length; i++) {
    mass += units[i] * Math.pow(WITHIN_GROUP_DIMINISH, i);
  }
  return Math.min(1.75, mass * boost);
}

function alertMembership(crossValidation?: CrossValidationResult): {
  confirmedEvidence: Set<string>;
  pendingEvidence: Set<string>;
} {
  const confirmedEvidence = new Set<string>();
  const pendingEvidence = new Set<string>();
  if (!crossValidation) {
    return { confirmedEvidence, pendingEvidence };
  }
  for (const a of crossValidation.alerts) {
    const evSet = a.status === "confirmed" ? confirmedEvidence : pendingEvidence;
    // Alerts don't embed finding ids; membership is by shared evidence tokens.
    for (const ev of a.evidenceRefs) evSet.add(ev);
  }
  return { confirmedEvidence, pendingEvidence };
}

function groupCorrobBoost(
  group: AgentFinding[],
  confirmedEvidence: Set<string>,
  pendingEvidence: Set<string>
): number {
  const refs = group.flatMap((f) => f.evidenceRefs);
  if (refs.some((r) => confirmedEvidence.has(r))) return CORROB_GROUP_BOOST;
  if (refs.some((r) => pendingEvidence.has(r))) return PENDING_GROUP_BOOST;
  return 1;
}

export function computePipelineIntensity(
  findings: AgentFinding[],
  crossValidation?: CrossValidationResult,
  structured?: StructuredRiskInput
): {
  intensity: number;
  corroboration: number;
  structuredResidual: number;
  pipelineRaw: number;
  groupCount: number;
  independentMass: number;
  avgGroupSeverity: number;
  avgGroupConfidence: number;
  dbscanFindingCount: number;
  uncoveredNoise: number;
} {
  const { confirmedEvidence, pendingEvidence } = alertMembership(crossValidation);
  const groups = groupFindingsBySharedEvidence(findings);

  let independentMass = 0;
  let sevSum = 0;
  let confSum = 0;
  for (const g of groups) {
    const boost = groupCorrobBoost(g, confirmedEvidence, pendingEvidence);
    independentMass += groupMass(g, boost);
    // Proxies for breakdown attribution (max sev / conf per group)
    let maxSev = 0;
    let maxConf = 0;
    for (const f of g) {
      maxSev = Math.max(maxSev, SEV_WEIGHT[f.severity]);
      maxConf = Math.max(maxConf, clamp01(f.confidence));
    }
    sevSum += maxSev;
    confSum += maxConf;
  }

  const groupCount = groups.length;
  const avgGroupSeverity = groupCount > 0 ? sevSum / groupCount : 0;
  const avgGroupConfidence = groupCount > 0 ? confSum / groupCount : 0;

  const intensity = clamp100(100 * (1 - Math.exp(-independentMass / INTENSITY_TAU)));

  const confirmedCount = crossValidation?.confirmedCount ?? 0;
  const pendingCount = crossValidation?.pendingCount ?? 0;
  const corroboration = clamp100(
    100 * Math.min(1, (confirmedCount * 1.0 + pendingCount * 0.4) / CORROB_SATURATION)
  );

  const dbscanFindingCount = findings.filter((f) => f.fraudType === DBSCAN_OUTLIER_FRAUD_TYPE).length;
  const noiseCount = Math.max(0, structured?.noiseCount ?? 0);
  const pointCount = Math.max(0, structured?.pointCount ?? 0);
  const uncoveredNoise = Math.max(0, noiseCount - dbscanFindingCount);
  const rawRatio = pointCount > 0 ? uncoveredNoise / pointCount : 0;
  const sampleDamp = pointCount > 0 ? Math.min(1, pointCount / STRUCTURED_SAMPLE_FLOOR) : 0;
  const structuredResidual = clamp100(100 * Math.min(STRUCTURED_RATIO_CAP, rawRatio) * sampleDamp);

  const pipelineRaw = clamp100(
    PIPELINE_BLEND.intensity * intensity +
      PIPELINE_BLEND.corroboration * corroboration +
      PIPELINE_BLEND.structured * structuredResidual
  );

  return {
    intensity,
    corroboration,
    structuredResidual,
    pipelineRaw,
    groupCount,
    independentMass,
    avgGroupSeverity,
    avgGroupConfidence,
    dbscanFindingCount,
    uncoveredNoise,
  };
}

function emptyCompliance(): ComplianceResult {
  return {
    checks: [],
    passCount: 0,
    violationCount: 0,
    warningCount: 0,
    healthScore: 100,
    totalPenaltyExposure: "No material penalty exposure identified.",
  };
}

function emptyRatios(): RatioResult {
  return {
    metrics: [],
    avgDeviation: 0,
    narrative: "No ratios computed.",
    scope: "unavailable",
    unavailableStatementRatios: [],
  };
}

/**
 * Compute the 0–100 weighted fraud-risk score.
 *
 * @param structuredNoiseRatioOrOpts Legacy 4th-arg noise ratio OR options object.
 */
export function computeRisk(
  findings: AgentFinding[],
  compliance: ComplianceResult = emptyCompliance(),
  ratios: RatioResult = emptyRatios(),
  structuredNoiseRatioOrOpts: number | (ComputeRiskOptions & { structuredNoiseRatio?: number }) = 0
): RiskScore {
  const opts: ComputeRiskOptions & { structuredNoiseRatio?: number } =
    typeof structuredNoiseRatioOrOpts === "number"
      ? { structuredNoiseRatio: structuredNoiseRatioOrOpts }
      : structuredNoiseRatioOrOpts ?? {};

  const structured: StructuredRiskInput | undefined = opts.structured
    ? opts.structured
    : typeof opts.structuredNoiseRatio === "number"
      ? {
          noiseCount: 0,
          pointCount: 0,
          noiseRatio: opts.structuredNoiseRatio,
        }
      : undefined;

  // Legacy bare noiseRatio without point counts: treat as residual-only hint with
  // unknown coverage (assume findings already include DBSCAN → residual 0 unless
  // no density findings exist). Prefer callers passing structured {noiseCount, pointCount}.
  let structuredInput = structured;
  if (
    structuredInput &&
    structuredInput.pointCount === 0 &&
    typeof structuredInput.noiseRatio === "number" &&
    structuredInput.noiseRatio > 0
  ) {
    // Approximate: if no DBSCAN findings, allow a heavily damped residual from ratio alone.
    const hasDbscanFindings = findings.some((f) => f.fraudType === DBSCAN_OUTLIER_FRAUD_TYPE);
    if (!hasDbscanFindings) {
      structuredInput = {
        noiseCount: Math.round(structuredInput.noiseRatio * STRUCTURED_SAMPLE_FLOOR),
        pointCount: STRUCTURED_SAMPLE_FLOOR,
      };
    } else {
      structuredInput = { noiseCount: 0, pointCount: 0 };
    }
  }

  const pipe = computePipelineIntensity(findings, opts.crossValidation, structuredInput);
  const pipelineRaw = round1(pipe.pipelineRaw);

  /* ---- compliance (20%) — missing checks must not score as "clean 0" ---- */
  const applicable = compliance.checks.filter((c) => c.status !== "not_applicable");
  const violationWeightSum = applicable.reduce((s, c) => {
    if (c.status === "violation") return s + c.weight;
    if (c.status === "warning") return s + c.weight * 0.5;
    return s;
  }, 0);
  const maxPossible = applicable.length;
  // Zero applicable checks ⇒ compliance leg unavailable (not a perfect pass).
  const complianceUnavailable = maxPossible === 0;
  const complianceRaw = round1(
    complianceUnavailable ? 0 : 100 * Math.min(violationWeightSum / maxPossible, 1)
  );

  /* ---- ratios (10%) — mode-aware; never treat missing statements as "clean 0" ---- */
  const ratioScope =
    ratios.scope ??
    (ratios.metrics.length > 0 ? "statement_and_ledger" : "unavailable");
  // Only `unavailable` redistributes the 10% leg. Ledger hygiene and demo statement
  // scopes keep their weight even when avgDeviation is 0 (computed, not missing).
  const ratiosUnavailable = ratioScope === "unavailable";

  const ratiosRaw = ratiosUnavailable
    ? 0
    : round1(100 * Math.min(Math.max(ratios.avgDeviation, 0), 1));

  // Renormalize active legs so unavailable components cannot silently lower risk.
  const baseWeights = {
    pipeline: RISK_WEIGHTS.pipeline,
    compliance: complianceUnavailable ? 0 : RISK_WEIGHTS.compliance,
    ratios: ratiosUnavailable ? 0 : RISK_WEIGHTS.ratios,
  };
  const weightSum = baseWeights.pipeline + baseWeights.compliance + baseWeights.ratios;
  const pipelineWeight = weightSum > 0 ? baseWeights.pipeline / weightSum : 1;
  const complianceWeight = weightSum > 0 ? baseWeights.compliance / weightSum : 0;
  const ratiosWeight = weightSum > 0 ? baseWeights.ratios / weightSum : 0;

  const ratioDetail = ratiosUnavailable
    ? "Ratio leg unavailable (no computable metrics) — weight redistributed so missing statements are not treated as zero risk"
    : ratioScope === "ledger_hygiene"
      ? `Ledger-hygiene only (statement ratios N/A) · avg deviation ${(ratios.avgDeviation * 100).toFixed(1)}% across ${ratios.metrics.length} metrics — Systems Limited statement figures were not used`
      : `Average normalised deviation ${(ratios.avgDeviation * 100).toFixed(1)}% across ${ratios.metrics.length} monitored ratios`;

  const complianceDetail = complianceUnavailable
    ? "Compliance leg unavailable (no applicable checks) — weight redistributed so missing checks are not treated as zero risk"
    : `${compliance.violationCount} violations + ${compliance.warningCount} warnings of ${applicable.length} applicable checks (SOX / SEC / GAAP / FinCEN)`;

  const components = [
    {
      key: "pipeline" as const,
      label: "Pipeline Intensity",
      rawScore: pipelineRaw,
      weight: round1(pipelineWeight * 100) / 100,
      contribution: round1(pipelineRaw * pipelineWeight),
      detail: `${findings.length} findings · ${pipe.groupCount} independent evidence groups · intensity ${round1(pipe.intensity)} · corroboration ${round1(pipe.corroboration)} (${opts.crossValidation?.confirmedCount ?? 0} confirmed) · structured residual ${round1(pipe.structuredResidual)} (uncovered noise ${pipe.uncoveredNoise})`,
    },
    {
      key: "compliance" as const,
      label: complianceUnavailable
        ? "Regulatory Compliance (unavailable)"
        : "Regulatory Compliance",
      rawScore: complianceRaw,
      weight: round1(complianceWeight * 100) / 100,
      contribution: round1(complianceRaw * complianceWeight),
      detail: complianceDetail,
    },
    {
      key: "ratios" as const,
      label:
        ratioScope === "ledger_hygiene"
          ? "Ledger Hygiene Deviations"
          : ratiosUnavailable
            ? "Financial Ratio Deviations (unavailable)"
            : "Financial Ratio Deviations",
      rawScore: ratiosRaw,
      weight: round1(ratiosWeight * 100) / 100,
      contribution: round1(ratiosRaw * ratiosWeight),
      detail: ratioDetail,
    },
  ];

  const total = round1(
    clamp100(components.reduce((s, c) => s + c.rawScore * c.weight, 0))
  );

  /* ---- explainable breakdown (sums to total within rounding) ---- */
  const intensityToTotal = pipelineWeight * PIPELINE_BLEND.intensity * pipe.intensity;
  const vProxy = pipe.groupCount > 0 ? 1 - Math.exp(-pipe.groupCount / 4) : 0;
  const sProxy = pipe.avgGroupSeverity;
  const cProxy = pipe.avgGroupConfidence;
  const proxySum = vProxy + sProxy + cProxy;
  const breakdown: RiskBreakdown = {
    findingVolume: round1(proxySum > 0 ? intensityToTotal * (vProxy / proxySum) : 0),
    severity: round1(proxySum > 0 ? intensityToTotal * (sProxy / proxySum) : 0),
    confidence: round1(proxySum > 0 ? intensityToTotal * (cProxy / proxySum) : 0),
    corroboration: round1(pipelineWeight * PIPELINE_BLEND.corroboration * pipe.corroboration),
    structuredAnomaly: round1(pipelineWeight * PIPELINE_BLEND.structured * pipe.structuredResidual),
    compliance: components[1].contribution,
    ratios: components[2].contribution,
  };

  // Absorb rounding drift into findingVolume so displayed parts stay consistent with total.
  const partsSum =
    breakdown.findingVolume +
    breakdown.severity +
    breakdown.confidence +
    breakdown.corroboration +
    breakdown.structuredAnomaly +
    breakdown.compliance +
    breakdown.ratios;
  breakdown.findingVolume = round1(breakdown.findingVolume + (total - partsSum));

  const band =
    total >= 80 ? "Critical" : total >= 55 ? "High" : total >= 30 ? "Moderate" : "Low";
  const bandColor =
    band === "Critical"
      ? "#e11d48"
      : band === "High"
        ? "#f59e0b"
        : band === "Moderate"
          ? "#fbbf24"
          : "#10b981";

  const plain =
    band === "Critical"
      ? "Multiple independent detection signals and regulation checks agree: this data set shows a strong, coordinated suspicious pattern. Escalate for forensic review — the score summarises evidence intensity, it is not proof of fraud by itself."
      : band === "High"
        ? "Several serious indicators are corroborated across agents or controls, and regulation checks are failing. A targeted review is warranted before the next filing."
        : band === "Moderate"
          ? "Some suspicious patterns exist but most checks pass. Keep monitoring and review the flagged items."
          : "The data looks clean. No material fraud indicators were found.";

  const redistributedBits = [
    complianceUnavailable ? "compliance unavailable" : null,
    ratiosUnavailable ? "ratios unavailable" : null,
  ].filter(Boolean);
  const formula =
    redistributedBits.length > 0
      ? `Risk = ${components[0].weight.toFixed(2)} × ${components[0].rawScore} + ${components[1].weight.toFixed(2)} × ${components[1].rawScore} + ${components[2].weight.toFixed(2)} × ${components[2].rawScore} (${redistributedBits.join("; ")}; weights renormalized) = ${total}`
      : `Risk = 0.70 × ${components[0].rawScore} + 0.20 × ${components[1].rawScore} + 0.10 × ${components[2].rawScore} = ${total}`;

  return {
    total,
    band,
    bandColor,
    components,
    formula,
    plain,
    breakdown,
  };
}
