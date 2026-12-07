/**
 * Risk scoring redesign tests.
 * Run: npm run test:risk
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const {
  computeRisk,
  computePipelineIntensity,
  RISK_WEIGHTS,
} = await import("../src/lib/finsight/engine/risk.ts");
const { crossValidate } = await import("../src/lib/finsight/engine/crossval.ts");
const { DBSCAN_OUTLIER_FRAUD_TYPE } = await import("../src/lib/finsight/engine/agents.ts");
const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { DOCS } = await import("../src/lib/finsight/data/docs.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function finding(partial) {
  return {
    id: "F-X",
    agentId: "payment_agent",
    title: "Test finding",
    severity: "medium",
    confidence: 0.7,
    evidenceRefs: ["TX-1"],
    detail: "d",
    plain: "p",
    regulationRefs: [],
    fraudType: "Control override — timing",
    ...partial,
  };
}

const emptyCompliance = {
  checks: [],
  passCount: 0,
  violationCount: 0,
  warningCount: 0,
  healthScore: 100,
  totalPenaltyExposure: "—",
};

/** Computed-but-zero ratio leg (keeps classic 70/20/10). Distinct from scope:"unavailable". */
const emptyRatios = {
  metrics: [],
  avgDeviation: 0,
  narrative: "",
  scope: "statement_and_ledger",
  unavailableStatementRatios: [],
};

const mildCompliance = {
  ...emptyCompliance,
  checks: [
    { id: "C1", body: "SOX", rule: "x", title: "t", status: "pass", detail: "", plain: "", penaltyNote: "—", weight: 0, evidenceRefs: [] },
  ],
  passCount: 1,
};

function score(findings, opts = {}) {
  // Default to mildCompliance so classic 70/20/10 stays active; empty check lists
  // are treated as an unavailable compliance leg (see dedicated test below).
  return computeRisk(findings, opts.compliance ?? mildCompliance, opts.ratios ?? emptyRatios, {
    crossValidation: opts.crossValidation ?? crossValidate(findings),
    structured: opts.structured ?? { noiseCount: 0, pointCount: 20, noiseRatio: 0 },
  });
}

function breakdownSum(b) {
  return (
    b.findingVolume +
    b.severity +
    b.confidence +
    b.corroboration +
    b.structuredAnomaly +
    b.compliance +
    b.ratios
  );
}

const results = {};

/* ---- 1. Empty findings → baseline low / zero pipeline ---- */
{
  const r = score([]);
  assert(r.total >= 0 && r.total <= 100, "empty in range");
  assert(r.components[0].rawScore === 0, `empty pipeline should be 0, got ${r.components[0].rawScore}`);
  assert(r.band === "Low", "empty → Low");
  assert(Math.abs(breakdownSum(r.breakdown) - r.total) < 0.15, "breakdown sums to total");
  results.empty = { total: r.total };
}

/* ---- 2. One low-confidence finding → relatively low risk ---- */
{
  const one = score([
    finding({ id: "F1", severity: "low", confidence: 0.55, evidenceRefs: ["TX-A"] }),
  ]);
  assert(one.total < 30, `single low-conf should stay low, got ${one.total}`);
  results.oneLow = { total: one.total, pipeline: one.components[0].rawScore };
}

/* ---- 3. Multiple independent findings increase risk ---- */
{
  const one = score([finding({ id: "F1", severity: "high", confidence: 0.8, evidenceRefs: ["TX-1"], agentId: "invoice_agent" })]);
  const many = score([
    finding({ id: "F1", severity: "high", confidence: 0.8, evidenceRefs: ["TX-1"], agentId: "invoice_agent" }),
    finding({ id: "F2", severity: "high", confidence: 0.8, evidenceRefs: ["TX-2"], agentId: "payment_agent" }),
    finding({ id: "F3", severity: "high", confidence: 0.8, evidenceRefs: ["TX-3"], agentId: "vendor_agent" }),
    finding({ id: "F4", severity: "high", confidence: 0.8, evidenceRefs: ["TX-4"], agentId: "compliance_agent" }),
  ]);
  assert(many.total > one.total, `independent volume should raise risk (${one.total} → ${many.total})`);
  results.volume = { one: one.total, many: many.total };
}

/* ---- 4. High severity increases more than low severity ---- */
{
  const lows = score([
    finding({ id: "L1", severity: "low", confidence: 0.85, evidenceRefs: ["TX-1"] }),
    finding({ id: "L2", severity: "low", confidence: 0.85, evidenceRefs: ["TX-2"] }),
    finding({ id: "L3", severity: "low", confidence: 0.85, evidenceRefs: ["TX-3"] }),
  ]);
  const highs = score([
    finding({ id: "H1", severity: "critical", confidence: 0.85, evidenceRefs: ["TX-1"] }),
    finding({ id: "H2", severity: "critical", confidence: 0.85, evidenceRefs: ["TX-2"] }),
    finding({ id: "H3", severity: "critical", confidence: 0.85, evidenceRefs: ["TX-3"] }),
  ]);
  assert(highs.total > lows.total, `severity must matter (${lows.total} vs ${highs.total})`);
  results.severity = { lows: lows.total, highs: highs.total };
}

/* ---- 5. High confidence contributes more than low confidence ---- */
{
  const lowC = score([
    finding({ id: "A", severity: "high", confidence: 0.55, evidenceRefs: ["TX-1"] }),
    finding({ id: "B", severity: "high", confidence: 0.55, evidenceRefs: ["TX-2"] }),
  ]);
  const highC = score([
    finding({ id: "A", severity: "high", confidence: 0.95, evidenceRefs: ["TX-1"] }),
    finding({ id: "B", severity: "high", confidence: 0.95, evidenceRefs: ["TX-2"] }),
  ]);
  assert(highC.total > lowC.total, `confidence must matter (${lowC.total} vs ${highC.total})`);
  results.confidence = { lowC: lowC.total, highC: highC.total };
}

/* ---- 6. Corroborated findings contribute more than isolated ---- */
{
  const isolated = [
    finding({
      id: "F-ISO",
      agentId: "invoice_agent",
      severity: "high",
      confidence: 0.85,
      evidenceRefs: ["TX-9"],
      fraudType: "Billing scheme — invoice splitting",
    }),
  ];
  const corroborated = [
    finding({
      id: "F-A",
      agentId: "invoice_agent",
      severity: "high",
      confidence: 0.85,
      evidenceRefs: ["TX-9"],
      fraudType: "Billing scheme — invoice splitting",
    }),
    finding({
      id: "F-B",
      agentId: "payment_agent",
      severity: "high",
      confidence: 0.85,
      evidenceRefs: ["TX-9"],
      fraudType: "Billing scheme — duplicate payment",
    }),
  ];
  const iso = score(isolated);
  const cor = score(corroborated);
  assert(crossValidate(corroborated).confirmedCount >= 1, "shared evidence should confirm");
  assert(cor.total > iso.total, `corroboration should raise risk (${iso.total} → ${cor.total})`);
  assert(cor.breakdown.corroboration >= iso.breakdown.corroboration, "corroboration breakdown");
  results.corrob = { iso: iso.total, cor: cor.total, corBreak: cor.breakdown.corroboration };
}

/* ---- 7. Duplicate findings do not artificially inflate ---- */
{
  const unique = score([
    finding({ id: "F1", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"], agentId: "invoice_agent" }),
  ]);
  const dupes = score([
    finding({ id: "F1", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"], agentId: "invoice_agent" }),
    finding({ id: "F2", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"], agentId: "invoice_agent" }),
    finding({ id: "F3", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"], agentId: "invoice_agent" }),
    finding({ id: "F4", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"], agentId: "invoice_agent" }),
  ]);
  // Same evidence group → should stay close (within-group diminish), not 4× unique
  assert(dupes.total < unique.total * 2.2, `dupes must not ~4x inflate (${unique.total} vs ${dupes.total})`);
  const g1 = computePipelineIntensity([
    finding({ id: "F1", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"] }),
  ]);
  const g4 = computePipelineIntensity([
    finding({ id: "F1", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"] }),
    finding({ id: "F2", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"] }),
    finding({ id: "F3", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"] }),
    finding({ id: "F4", severity: "high", confidence: 0.9, evidenceRefs: ["TX-1", "TX-2"] }),
  ]);
  assert(g1.groupCount === 1 && g4.groupCount === 1, "shared evidence → one group");
  assert(g4.independentMass < g1.independentMass * 2, "within-group mass must diminish");
  results.dupes = { unique: unique.total, dupes: dupes.total, mass1: g1.independentMass, mass4: g4.independentMass };
}

/* ---- 8. DBSCAN accounted for without double-counting ---- */
{
  const dbFindings = [
    finding({
      id: "F-PAY-006-TX-N1",
      severity: "medium",
      confidence: 0.58,
      evidenceRefs: ["TX-N1"],
      fraudType: DBSCAN_OUTLIER_FRAUD_TYPE,
    }),
    finding({
      id: "F-PAY-006-TX-N2",
      severity: "medium",
      confidence: 0.58,
      evidenceRefs: ["TX-N2"],
      fraudType: DBSCAN_OUTLIER_FRAUD_TYPE,
    }),
  ];
  const covered = computePipelineIntensity(dbFindings, crossValidate(dbFindings), {
    noiseCount: 2,
    pointCount: 40,
  });
  assert(covered.uncoveredNoise === 0, "covered noise → uncovered 0");
  assert(covered.structuredResidual === 0, "no residual when findings cover noise");

  const uncovered = computePipelineIntensity([], undefined, {
    noiseCount: 2,
    pointCount: 40,
  });
  assert(uncovered.structuredResidual > 0, "uncovered noise contributes residual");
  assert(uncovered.structuredResidual < 40, "residual capped / damped");

  const withBoth = score(dbFindings, {
    structured: { noiseCount: 2, pointCount: 40 },
  });
  const findingsOnly = score(dbFindings, {
    structured: { noiseCount: 0, pointCount: 40 },
  });
  // Adding covered noiseCount must not jump the score vs findings-only
  assert(
    Math.abs(withBoth.total - findingsOnly.total) < 0.2,
    `covered noise must not double-count (${findingsOnly.total} vs ${withBoth.total})`
  );
  results.dbscan = {
    coveredResidual: covered.structuredResidual,
    uncoveredResidual: uncovered.structuredResidual,
    withBoth: withBoth.total,
    findingsOnly: findingsOnly.total,
  };
}

/* ---- 9. Small ledger high noise ratio ≠ extreme risk ---- */
{
  const tiny = computePipelineIntensity([], undefined, {
    noiseCount: 3,
    pointCount: 3, // 100% noise
  });
  assert(tiny.structuredResidual < 25, `tiny ledger residual damped, got ${tiny.structuredResidual}`);
  const r = score([], { structured: { noiseCount: 3, pointCount: 3 } });
  assert(r.total < 20, `tiny all-noise ledger must not be extreme, got ${r.total}`);
  results.tinyLedger = { residual: tiny.structuredResidual, total: r.total };
}

/* ---- 10. Clamp 0–100 ---- */
{
  const flood = Array.from({ length: 40 }, (_, i) =>
    finding({
      id: `F-${i}`,
      severity: "critical",
      confidence: 0.99,
      evidenceRefs: [`TX-${i}`],
      agentId: i % 2 === 0 ? "invoice_agent" : "payment_agent",
      fraudType: "Billing scheme — invoice splitting",
    })
  );
  const r = score(flood, {
    compliance: {
      ...emptyCompliance,
      checks: Array.from({ length: 8 }, (_, i) => ({
        id: `C${i}`,
        body: "SOX",
        rule: "r",
        title: "t",
        status: "violation",
        detail: "",
        plain: "",
        penaltyNote: "x",
        weight: 1,
        evidenceRefs: [],
      })),
      violationCount: 8,
    },
    ratios: {
      metrics: [],
      avgDeviation: 1,
      narrative: "",
      scope: "statement_and_ledger",
      unavailableStatementRatios: [],
    },
  });
  assert(r.total <= 100 && r.total >= 0, `flood clamp ${r.total}`);
  assert(r.components.every((c) => c.rawScore >= 0 && c.rawScore <= 100));
  results.clamp = { total: r.total };
}

/* ---- Unavailable ratios redistribute 10% (Fix 4) — not silent zero ---- */
{
  const withZeroRatio = score(
    [finding({ id: "U1", severity: "high", confidence: 0.85, evidenceRefs: ["TX-1"] })],
    {
      compliance: mildCompliance,
      ratios: {
        metrics: [],
        avgDeviation: 0,
        narrative: "",
        scope: "statement_and_ledger",
        unavailableStatementRatios: [],
      },
    }
  );
  const unavailable = score(
    [finding({ id: "U1", severity: "high", confidence: 0.85, evidenceRefs: ["TX-1"] })],
    {
      compliance: mildCompliance,
      ratios: {
        metrics: [],
        avgDeviation: 0,
        narrative: "unavailable",
        scope: "unavailable",
        unavailableStatementRatios: [],
      },
    }
  );
  assert(withZeroRatio.components[2].weight === 0.1, "computed-zero keeps 10% ratio weight");
  assert(unavailable.components[2].weight === 0, "unavailable drops ratio weight");
  assert(
    Math.abs(unavailable.components[0].weight + unavailable.components[1].weight - 1) < 0.001,
    "unavailable redistributes to pipeline+compliance"
  );
  assert(
    unavailable.total >= withZeroRatio.total - 0.05,
    `unavailable must not understate vs silent-zero (${unavailable.total} vs ${withZeroRatio.total})`
  );
  assert(unavailable.components[2].detail.toLowerCase().includes("unavailable"));
  results.unavailableRatio = {
    zeroLeg: withZeroRatio.total,
    redistributed: unavailable.total,
  };
}

/* ---- Empty compliance checks redistribute 20% — not silent zero risk ---- */
{
  const withChecks = score(
    [finding({ id: "C-U1", severity: "high", confidence: 0.85, evidenceRefs: ["TX-1"] })],
    { compliance: mildCompliance }
  );
  const noChecks = score(
    [finding({ id: "C-U1", severity: "high", confidence: 0.85, evidenceRefs: ["TX-1"] })],
    { compliance: emptyCompliance }
  );
  assert(noChecks.components[1].weight === 0, "empty compliance drops compliance weight");
  assert(
    Math.abs(noChecks.components[0].weight + noChecks.components[2].weight - 1) < 0.001,
    "empty compliance redistributes to pipeline+ratios"
  );
  assert(
    noChecks.total >= withChecks.total - 0.05,
    `empty compliance must not understate vs silent-zero (${noChecks.total} vs ${withChecks.total})`
  );
  assert(noChecks.components[1].detail.toLowerCase().includes("unavailable"));
  results.unavailableCompliance = {
    withChecks: withChecks.total,
    noChecks: noChecks.total,
  };
}

/* ---- 11. Adding independent evidence does not reduce risk ---- */
{
  const base = [
    finding({ id: "F1", severity: "high", confidence: 0.8, evidenceRefs: ["TX-1"], agentId: "invoice_agent" }),
  ];
  const more = [
    ...base,
    finding({ id: "F2", severity: "high", confidence: 0.8, evidenceRefs: ["TX-2"], agentId: "payment_agent" }),
  ];
  const a = score(base);
  const b = score(more);
  assert(b.total >= a.total - 0.05, `monotonicity violated ${a.total} → ${b.total}`);
  results.mono = { a: a.total, b: b.total };
}

/* ---- Weights preserved ---- */
{
  assert(RISK_WEIGHTS.pipeline === 0.7 && RISK_WEIGHTS.compliance === 0.2 && RISK_WEIGHTS.ratios === 0.1);
}

/* ---- Orchestrator integration: demo + ledger isolation ---- */
{
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo.risk.total >= 0 && demo.risk.total <= 100);
  assert(demo.risk.breakdown, "demo exposes breakdown");
  assert(Math.abs(breakdownSum(demo.risk.breakdown) - demo.risk.total) < 0.2);

  const clean = [
    { id: "TX-R1", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1000, category: "G", department: "O", approver: "a", hourOfDay: 10, isWeekend: false },
    { id: "TX-R2", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1020, category: "G", department: "O", approver: "a", hourOfDay: 11, isWeekend: false },
    { id: "TX-R3", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 980, category: "G", department: "O", approver: "a", hourOfDay: 10, isWeekend: false },
    { id: "TX-R4", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1010, category: "G", department: "O", approver: "a", hourOfDay: 9, isWeekend: false },
    { id: "TX-R5", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 995, category: "G", department: "O", approver: "a", hourOfDay: 14, isWeekend: false },
    { id: "TX-R6", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1005, category: "G", department: "O", approver: "a", hourOfDay: 12, isWeekend: false },
  ];
  const ledger = await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: clean, docs: [] });
  assert(ledger.documentSource === "ledger");
  for (const f of ledger.agents.flatMap((a) => a.findings)) {
    for (const ref of f.evidenceRefs) {
      if (ref.startsWith("DOC-")) assert(!DOCS.some((d) => d.id === ref), `doc leak ${ref}`);
    }
  }
  results.orch = {
    demo: demo.risk.total,
    demoBand: demo.risk.band,
    demoPipeline: demo.risk.components[0].rawScore,
    demoConfirmed: demo.crossValidation.confirmedCount,
    ledger: ledger.risk.total,
    ledgerBand: ledger.risk.band,
    ledgerPipeline: ledger.risk.components[0].rawScore,
  };
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("PASS risk scoring");
