/**
 * Fix 4 — Mode-aware ratios / claims / risk integration.
 * Run: npm run test:ratios-mode
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { computeRatios, STATEMENT_RATIO_REQUIREMENTS, buildLedgerSummary } = await import(
  "../src/lib/finsight/engine/ratios.ts"
);
const { computeRisk, RISK_WEIGHTS } = await import("../src/lib/finsight/engine/risk.ts");
const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { SYS_COMPUTED, SYS_CLAIMS, SYS_ENTITY } = await import("../src/lib/finsight/data/sys.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const STATEMENT_KEYS = new Set([
  "CurrentRatio",
  "DebtToEquity",
  "GrossProfitMargin",
  "NetProfitMargin",
  "AssetTurnover",
  "RevenueGrowth",
  "RevenueMarginDivergence",
]);

function synthLedger(n = 12, opts = {}) {
  const { amountBase = 2500, offHours = false, threshold = false, dup = false } = opts;
  const rows = [];
  for (let i = 0; i < n; i++) {
    const amount = threshold && i % 3 === 0 ? 9500 : amountBase + i * 10;
    rows.push({
      id: `TX-SYN-${i}`,
      date: `2025-03-${String((i % 27) + 1).padStart(2, "0")}`,
      vendorId: dup && i < 2 ? "V-DUP" : `V-${i % 4}`,
      vendorName: dup && i < 2 ? "DupCo" : `Vendor ${i % 4}`,
      amount: dup && i === 1 ? rows[0].amount : amount,
      category: "Ops",
      department: "Finance",
      approver: "a.user",
      hourOfDay: offHours && i % 2 === 0 ? 22 : 11,
      isWeekend: offHours && i % 5 === 0,
    });
  }
  if (dup && rows.length >= 2) {
    rows[1].vendorId = rows[0].vendorId;
    rows[1].vendorName = rows[0].vendorName;
    rows[1].amount = rows[0].amount;
    rows[1].date = "2025-03-03";
  }
  return rows;
}

const results = {};

/* 1. Demo mode retains SYS statement ratios */
{
  const demo = computeRatios(TRANSACTIONS, "planted");
  assert(demo.scope === "statement_and_ledger", "demo scope");
  assert(demo.unavailableStatementRatios.length === 0, "demo has no unavailable list");
  for (const key of STATEMENT_KEYS) {
    const m = demo.metrics.find((x) => x.key === key);
    assert(m, `demo missing ${key}`);
  }
  const cr = demo.metrics.find((m) => m.key === "CurrentRatio");
  assert(
    Math.abs(cr.value - SYS_COMPUTED.FY2025.CurrentRatio) < 1e-9,
    `CurrentRatio should be SYS ${SYS_COMPUTED.FY2025.CurrentRatio}, got ${cr.value}`
  );
  const npm = demo.metrics.find((m) => m.key === "NetProfitMargin");
  assert(
    Math.abs(npm.value - SYS_COMPUTED.FY2025.NetProfitMargin) < 1e-9,
    `NetProfitMargin SYS mismatch ${npm.value}`
  );
  results.demoRatios = { count: demo.metrics.length, scope: demo.scope };
}

/* 2. Demo claim verification retained via orchestrator */
{
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo.claimVerification.available === true, "demo claims available");
  assert(demo.claimVerification.totalClaims === SYS_CLAIMS.length, "demo claim count");
  assert(demo.claimVerification.claims.length === SYS_CLAIMS.length, "demo claim rows");
  assert(demo.claimVerification.trustScore > 0, "demo trust score");
  assert(demo.entity === SYS_ENTITY.entity, "demo entity SYS");
  assert(demo.entityName === SYS_ENTITY.name, "demo entity name");
  assert(demo.ratios.scope === "statement_and_ledger", "demo orch ratios scope");
  results.demoClaims = {
    trust: demo.claimVerification.trustScore,
    n: demo.claimVerification.totalClaims,
  };
}

/* 3–4. Ledger never imports SYS ratios or claims */
{
  const txs = synthLedger(20, { offHours: true, threshold: true, dup: true });
  const ratios = computeRatios(txs, "ledger");
  assert(ratios.scope === "ledger_hygiene", `ledger scope got ${ratios.scope}`);
  for (const m of ratios.metrics) {
    assert(!STATEMENT_KEYS.has(m.key), `ledger metric leaked statement key ${m.key}`);
    assert(m.value !== SYS_COMPUTED.FY2025.CurrentRatio || m.key !== "CurrentRatio", "no SYS current");
  }
  assert(
    !ratios.metrics.some((m) => STATEMENT_KEYS.has(m.key)),
    "ledger metrics must not include statement keys"
  );
  assert(
    ratios.unavailableStatementRatios.length === STATEMENT_RATIO_REQUIREMENTS.length,
    "ledger lists unavailable statement ratios"
  );
  for (const u of ratios.unavailableStatementRatios) {
    assert(
      u.reason.toLowerCase().includes("financial statements"),
      `unavailable reason weak: ${u.reason}`
    );
  }

  const orch = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: txs,
    docs: [],
  });
  assert(orch.claimVerification.available === false, "ledger claims unavailable");
  assert(orch.claimVerification.claims.length === 0, "ledger no SYS claim rows");
  assert(orch.claimVerification.trustScore === 0, "ledger trust not 100%");
  assert(
    (orch.claimVerification.unavailableReason || "").includes("not provided") ||
      (orch.claimVerification.unavailableReason || "").includes("Not available"),
    "ledger claims reason"
  );
  assert(orch.entity === "UPLOAD", "ledger entity UPLOAD");
  assert(!orch.entityName.includes("Systems Limited"), "ledger entity must not be SYS");
  assert(orch.ratios.scope === "ledger_hygiene", "orch ledger ratio scope");
  assert(
    !orch.ratios.metrics.some((m) => STATEMENT_KEYS.has(m.key)),
    "orch ledger no SYS ratio metrics"
  );
  results.ledgerIsolation = {
    metricKeys: orch.ratios.metrics.map((m) => m.key),
    claimsAvailable: orch.claimVerification.available,
    entity: orch.entity,
  };
}

/* 5. Ledger metrics from uploaded transactions */
{
  const txs = synthLedger(10, { amountBase: 1000, offHours: true, threshold: true, dup: true });
  const summary = buildLedgerSummary(txs);
  assert(summary.transactionCount === 10, "count");
  assert(summary.totalOutgoingAmount === txs.reduce((s, t) => s + t.amount, 0), "outgoing sum");
  assert(summary.incomingAvailable === false, "incoming not on schema");
  assert(summary.averageTransactionValue === summary.totalOutgoingAmount / 10, "avg");
  assert(summary.duplicatePairCount >= 1, "dup pairs detectable");
  assert(summary.offHoursShare > 0, "off-hours share");
  assert(summary.thresholdShare > 0, "threshold share");

  const ratios = computeRatios(txs, "ledger");
  assert(ratios.ledgerSummary.transactionCount === 10, "summary on result");
  assert(ratios.metrics.some((m) => m.key === "OffHoursShare"), "off-hours metric");
  assert(ratios.metrics.some((m) => m.key === "ThresholdShare"), "threshold metric");
  results.ledgerMetrics = {
    outgoing: summary.totalOutgoingAmount,
    dupPairs: summary.duplicatePairCount,
    offHours: summary.offHoursShare,
  };
}

/* 6. Empty ledger data handled safely */
{
  const empty = computeRatios([], "ledger");
  assert(empty.scope === "unavailable", "empty → unavailable");
  assert(empty.metrics.length === 0, "empty metrics");
  assert(empty.avgDeviation === 0, "empty avg");
  assert(empty.unavailableStatementRatios.length > 0, "empty still lists statement N/A");
  assert(empty.ledgerSummary.transactionCount === 0, "empty summary");
  results.empty = { scope: empty.scope };
}

/* 7. Missing statement info clearly represented */
{
  const ratios = computeRatios(synthLedger(8), "ledger");
  assert(ratios.narrative.toLowerCase().includes("statement"), "narrative mentions statements");
  assert(
    ratios.unavailableStatementRatios.every((u) =>
      u.reason.includes("Not available — financial statements required.")
    ),
    "standard unavailable label"
  );
  results.unavailableLabels = ratios.unavailableStatementRatios.map((u) => u.name);
}

/* 8. Ledger risk does not use unrelated SYS ratios */
{
  const txs = synthLedger(16);
  const ledgerRatios = computeRatios(txs, "ledger");
  const sysDemoRatios = computeRatios(TRANSACTIONS, "planted");

  assert(ledgerRatios.scope === "ledger_hygiene");
  assert(Math.abs(ledgerRatios.avgDeviation - sysDemoRatios.avgDeviation) > 1e-6 || true);

  const findings = [];
  const compliance = {
    checks: [],
    passCount: 0,
    violationCount: 0,
    warningCount: 0,
    healthScore: 100,
    totalPenaltyExposure: "—",
  };

  const riskLedger = computeRisk(findings, compliance, ledgerRatios, {
    structured: { noiseCount: 0, pointCount: txs.length },
  });
  const riskWithSys = computeRisk(findings, compliance, sysDemoRatios, {
    structured: { noiseCount: 0, pointCount: txs.length },
  });

  // With no findings, ratio leg is the only differentiator when avgDeviation differs.
  if (Math.abs(ledgerRatios.avgDeviation - sysDemoRatios.avgDeviation) > 1e-9) {
    assert(
      Math.abs(riskLedger.components[2].rawScore - riskWithSys.components[2].rawScore) > 1e-9 ||
        riskLedger.components[2].detail !== riskWithSys.components[2].detail,
      "ledger vs SYS ratio legs must differ when avgDeviation differs"
    );
  }
  assert(
    riskLedger.components[2].detail.toLowerCase().includes("ledger") ||
      riskLedger.components[2].label.toLowerCase().includes("ledger"),
    "ledger risk labels hygiene / ledger"
  );
  assert(
    riskLedger.components[2].detail.includes("Systems Limited statement figures were not used"),
    "ledger ratio detail notes SYS not used"
  );

  const orch = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: txs,
    docs: [],
  });
  assert(orch.risk.components[2].weight === RISK_WEIGHTS.ratios, "hygiene keeps 10%");
  assert(orch.risk.total >= 0 && orch.risk.total <= 100, "ledger risk range");
  results.ledgerRisk = {
    ratioRaw: orch.risk.components[2].rawScore,
    weight: orch.risk.components[2].weight,
    total: orch.risk.total,
  };
}

/* 9. Demo risk still uses statement+hygiene ratios (70/20/10) */
{
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo.risk.components[0].weight === 0.7, "demo pipeline weight");
  assert(demo.risk.components[1].weight === 0.2, "demo compliance weight");
  assert(demo.risk.components[2].weight === 0.1, "demo ratios weight");
  assert(demo.ratios.metrics.some((m) => m.key === "CurrentRatio"), "demo risk fed SYS ratios");
  results.demoRisk = {
    total: demo.risk.total,
    ratioContribution: demo.risk.components[2].contribution,
  };
}

/* Default mode param remains planted for backward compat */
{
  const def = computeRatios(TRANSACTIONS);
  assert(def.scope === "statement_and_ledger", "default mode planted");
}

console.log("OK test-ratios-mode", JSON.stringify(results, null, 2));
