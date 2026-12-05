/**
 * Fix 7/8 — Smart Audit historical data integrity (Prisma-backed).
 * Uses an isolated test SQLite DB — never the user's production finsight.db.
 * Run: npm run test:smart-audit-history
 */
import path from "path";
import fs from "fs";
import { fileURLToPath } from "url";
import { execSync } from "child_process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const dataDir = path.join(root, ".data");
fs.mkdirSync(dataDir, { recursive: true });
const dbPath = path.join(dataDir, "test-smart-audit-history.db").replace(/\\/g, "/");
process.env.DATABASE_URL = `file:${dbPath}`;
process.env.LEDGER_ENCRYPTION_KEY = "test-ledger-encryption-key-32chars!!";
process.env.NODE_ENV = "test";

try {
  fs.unlinkSync(dbPath);
} catch {
  /* ok */
}

try {
  execSync("npx prisma generate", { stdio: "inherit", env: process.env });
} catch {
  console.warn("prisma generate skipped/locked — using existing client");
}
execSync("npx prisma db push --accept-data-loss --skip-generate", {
  stdio: "inherit",
  env: process.env,
});

const {
  resetAnalysisHistoryForTests,
  seedAnalysisHistoryForTests,
  recordAnalysisHistoryLegacy,
  listAnalysisHistory,
  getAnalysisHistoryView,
  compareLatestScores,
  buildRiskTrend,
  parseGraphSourceParam,
} = await import("../src/lib/finsight/engine/analysis-history.ts");

const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const results = {};

/* ---- empty / one / two records ---- */
{
  await resetAnalysisHistoryForTests();
  const empty = await getAnalysisHistoryView("planted");
  assert(empty.riskTrend.length === 0, "empty trend");
  assert(empty.comparison.message.includes("No historical"), "empty message");
  assert(!empty.comparison.available, "empty not available");
  assert(empty.storage === "prisma_database", "prisma storage");

  await recordAnalysisHistoryLegacy({
    runId: "RUN-A",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 40,
    findingCount: 5,
    criticalHighCount: 1,
    createdAt: "2025-01-01T10:00:00.000Z",
  });
  const one = await getAnalysisHistoryView("planted");
  assert(one.riskTrend.length === 1, "one point");
  assert(one.comparison.message.includes("at least two"), "one → no trend claim");
  assert(one.riskTrend[0].score === 40, "one score genuine");
  assert(!one.riskTrend.some((p) => String(p.period).includes("FY20")), "no FY fabrications");

  await recordAnalysisHistoryLegacy({
    runId: "RUN-B",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 50,
    findingCount: 8,
    criticalHighCount: 2,
    createdAt: "2025-01-02T10:00:00.000Z",
  });
  const two = await getAnalysisHistoryView("planted");
  assert(two.riskTrend.length === 2, "two points");
  assert(two.comparison.available === true, "comparison available");
  assert(two.comparison.absoluteChange === 10, `delta ${two.comparison.absoluteChange}`);
  assert(two.comparison.percentChange === 25, `pct ${two.comparison.percentChange}`);
  assert(two.comparison.previousScore === 40 && two.comparison.latestScore === 50, "scores");
  results.basic = { empty: 0, one: 1, two: 2, delta: 10 };
}

/* ---- ordering + duplicate runIds ---- */
{
  await resetAnalysisHistoryForTests();
  await seedAnalysisHistoryForTests({
    planted: [
      {
        runId: "RUN-2",
        graphSource: "planted",
        reportType: "10-Q",
        riskTotal: 30,
        findingCount: 3,
        criticalHighCount: 0,
        createdAt: "2025-03-01T00:00:00.000Z",
      },
      {
        runId: "RUN-1",
        graphSource: "planted",
        reportType: "10-Q",
        riskTotal: 20,
        findingCount: 2,
        criticalHighCount: 0,
        createdAt: "2025-02-01T00:00:00.000Z",
      },
      {
        runId: "RUN-1",
        graphSource: "planted",
        reportType: "10-Q",
        riskTotal: 99,
        findingCount: 9,
        criticalHighCount: 9,
        createdAt: "2025-02-01T00:00:00.000Z",
      },
    ],
    ledger: [],
  });
  const rows = await listAnalysisHistory("planted");
  assert(rows.length === 2, `dedupe got ${rows.length}`);
  assert(rows[0].runId === "RUN-1" && rows[1].runId === "RUN-2", "time order");
  assert(rows[0].riskTotal === 20, "first seed kept (no overwrite)");
  const trend = buildRiskTrend(rows);
  assert(trend[0].createdAt <= trend[1].createdAt, "trend ordered");
  results.orderDedupe = { n: rows.length };
}

/* ---- invalid scores handled ---- */
{
  await resetAnalysisHistoryForTests();
  await seedAnalysisHistoryForTests({
    planted: [
      {
        runId: "BAD",
        graphSource: "planted",
        reportType: "10-K",
        riskTotal: Number.NaN,
        findingCount: 1,
        criticalHighCount: 0,
        createdAt: "2025-01-01T00:00:00.000Z",
      },
      {
        runId: "OK",
        graphSource: "planted",
        reportType: "10-K",
        riskTotal: 12.5,
        findingCount: 1,
        criticalHighCount: 0,
        createdAt: "2025-01-02T00:00:00.000Z",
      },
    ],
    ledger: [],
  });
  const rows = await listAnalysisHistory("planted");
  assert(rows.length === 1 && rows[0].runId === "OK", "NaN dropped");
  results.invalid = { kept: rows.length };
}

/* ---- percent change zero denominator ---- */
{
  const cmp = compareLatestScores([
    {
      runId: "Z0",
      graphSource: "planted",
      reportType: "10-K",
      riskTotal: 0,
      riskScore: 0,
      riskLevel: "Low",
      findingCount: 0,
      criticalCount: 0,
      highCount: 0,
      mediumCount: 0,
      lowCount: 0,
      infoCount: 0,
      criticalHighCount: 0,
      transactionCount: 0,
      createdAt: "2025-01-01T00:00:00.000Z",
    },
    {
      runId: "Z1",
      graphSource: "planted",
      reportType: "10-K",
      riskTotal: 15,
      riskScore: 15,
      riskLevel: "Low",
      findingCount: 2,
      criticalCount: 0,
      highCount: 1,
      mediumCount: 0,
      lowCount: 0,
      infoCount: 0,
      criticalHighCount: 1,
      transactionCount: 0,
      createdAt: "2025-01-02T00:00:00.000Z",
    },
  ]);
  assert(cmp.available === true, "cmp available");
  assert(cmp.percentChange === null, "pct null when prev=0 and latest≠0");
  assert(cmp.absoluteChange === 15, "abs change");
  results.zeroDenom = { percentChange: cmp.percentChange };
}

/* ---- mode isolation ---- */
{
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "DEMO-1",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 64,
    findingCount: 20,
    criticalHighCount: 5,
    createdAt: "2025-01-01T00:00:00.000Z",
  });
  await recordAnalysisHistoryLegacy({
    runId: "LEDGER-1",
    graphSource: "ledger",
    reportType: "10-K",
    riskTotal: 18,
    findingCount: 4,
    criticalHighCount: 0,
    createdAt: "2025-01-01T01:00:00.000Z",
  });
  const demo = await getAnalysisHistoryView("planted");
  const ledger = await getAnalysisHistoryView("ledger");
  assert(demo.records.every((r) => r.graphSource === "planted"), "demo only planted");
  assert(ledger.records.every((r) => r.graphSource === "ledger"), "ledger only ledger");
  assert(!demo.records.some((r) => r.runId === "LEDGER-1"), "demo no ledger id");
  assert(!ledger.records.some((r) => r.runId === "DEMO-1"), "ledger no demo id");
  assert(!ledger.riskTrend.some((p) => p.score === 64), "ledger chart no demo score");
  results.isolation = { demoN: demo.records.length, ledgerN: ledger.records.length };
}

/* ---- invalid mode param ---- */
{
  assert(parseGraphSourceParam("planted") === "planted", "planted ok");
  assert(parseGraphSourceParam("ledger") === "ledger", "ledger ok");
  assert(parseGraphSourceParam("DEMO") === null, "reject DEMO string");
  assert(parseGraphSourceParam("bogus") === null, "reject bogus");
  assert(parseGraphSourceParam(null) === null, "reject null");
  results.modeValidation = true;
}

/* ---- orchestrator records genuine history; no FY fabrication ---- */
{
  await resetAnalysisHistoryForTests();
  const demo1 = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo1.smartAudit.historySource === "prisma_database", "source label");
  assert(demo1.smartAudit.historyMode === "planted", "mode planted");
  assert(demo1.historyPersisted?.ok === true, "history persisted");
  assert(
    !demo1.smartAudit.riskTrend.some((p) => /FY20\d{2}/.test(p.period)),
    "no FY20xx periods"
  );
  assert(demo1.smartAudit.riskTrend.length >= 1, "at least current recorded");
  assert(
    demo1.smartAudit.riskTrend.some((p) => p.runId === demo1.runId),
    "current run in trend"
  );
  assert(
    Math.abs(demo1.smartAudit.riskTrend.find((p) => p.runId === demo1.runId).score - demo1.risk.total) <
      0.05,
    "trend score matches risk.total"
  );

  const demo2 = await runAnalysis("10-Q", "admin", { graphSource: "planted" });
  assert(demo2.smartAudit.riskTrend.length >= 2, "second demo run grows history");
  assert(demo2.smartAudit.historyComparison.available === true, "comparison after 2");

  const ledger = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: [
      { id: "TX-H1", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1000, category: "G", department: "O", approver: "a", hourOfDay: 10, isWeekend: false },
      { id: "TX-H2", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1100, category: "G", department: "O", approver: "a", hourOfDay: 11, isWeekend: false },
      { id: "TX-H3", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1200, category: "G", department: "O", approver: "a", hourOfDay: 12, isWeekend: false },
      { id: "TX-H4", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1300, category: "G", department: "O", approver: "a", hourOfDay: 13, isWeekend: false },
      { id: "TX-H5", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1400, category: "G", department: "O", approver: "a", hourOfDay: 14, isWeekend: false },
      { id: "TX-H6", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1500, category: "G", department: "O", approver: "a", hourOfDay: 15, isWeekend: false },
    ],
    docs: [],
  });
  assert(ledger.smartAudit.historyMode === "ledger", "ledger history mode");
  const ledgerRows = await listAnalysisHistory("ledger");
  assert(
    ledger.smartAudit.riskTrend.every((p) => ledgerRows.some((r) => r.runId === p.runId)),
    "ledger trend only ledger records"
  );
  assert(
    !ledger.smartAudit.riskTrend.some((p) => p.runId === demo1.runId || p.runId === demo2.runId),
    "ledger trend excludes demo runs"
  );
  if (ledger.smartAudit.riskTrend.length === 1) {
    assert(ledger.smartAudit.historyComparison.available === false, "single ledger → no fake trend");
  }
  results.orch = {
    demoTrend: demo2.smartAudit.riskTrend.length,
    ledgerTrend: ledger.smartAudit.riskTrend.length,
    demoRisk: demo1.risk.total,
  };
}

/* ---- no synthetic previous from current alone ---- */
{
  await resetAnalysisHistoryForTests();
  const view = await getAnalysisHistoryView("ledger");
  assert(view.riskTrend.length === 0, "cleared");
  await recordAnalysisHistoryLegacy({
    runId: "ONLY",
    graphSource: "ledger",
    reportType: "10-K",
    riskTotal: 55,
    findingCount: 3,
    criticalHighCount: 1,
    createdAt: "2025-06-01T00:00:00.000Z",
  });
  const one = await getAnalysisHistoryView("ledger");
  assert(one.riskTrend.length === 1, "only one");
  assert(one.riskTrend[0].score === 55, "only genuine");
  assert(one.comparison.available === false, "no invented comparison");
  results.noFabrication = true;
}

console.log("OK test-smart-audit-history", JSON.stringify(results, null, 2));
