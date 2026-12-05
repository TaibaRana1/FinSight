/**
 * Fix 8 — Database-backed analysis history (Prisma AnalysisRun).
 * Isolated test SQLite — never mutates the user's production finsight.db.
 * Run: npm run test:database-history
 */
import path from "path";
import fs from "fs";
import { fileURLToPath } from "url";
import { execSync } from "child_process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const dataDir = path.join(root, ".data");
fs.mkdirSync(dataDir, { recursive: true });
const dbPath = path.join(dataDir, "test-database-history.db").replace(/\\/g, "/");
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
  recordAnalysisHistory,
  recordAnalysisHistoryLegacy,
  listAnalysisHistory,
  getAnalysisHistoryView,
  verifyAnalysisHistoryChain,
  parseGraphSourceParam,
  HISTORY_GENESIS,
} = await import("../src/lib/finsight/engine/analysis-history.ts");

const { runAnalysis, LedgerUploadRequiredError } = await import(
  "../src/lib/finsight/engine/orchestrator.ts"
);
const { db } = await import("../src/lib/db.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const results = {};

const sampleTxs = [
  { id: "TX-D1", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1000, category: "G", department: "O", approver: "a", hourOfDay: 10, isWeekend: false },
  { id: "TX-D2", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1100, category: "G", department: "O", approver: "a", hourOfDay: 11, isWeekend: false },
  { id: "TX-D3", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1200, category: "G", department: "O", approver: "a", hourOfDay: 12, isWeekend: false },
  { id: "TX-D4", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1300, category: "G", department: "O", approver: "a", hourOfDay: 13, isWeekend: false },
  { id: "TX-D5", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1400, category: "G", department: "O", approver: "a", hourOfDay: 14, isWeekend: false },
  { id: "TX-D6", date: "2025-01-15", vendorId: "V-1", vendorName: "A", amount: 1500, category: "G", department: "O", approver: "a", hourOfDay: 15, isWeekend: false },
];

/* ---- successful analysis creates DB record ---- */
{
  await resetAnalysisHistoryForTests();
  const r = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(r.historyPersisted?.ok === true, "persist ok");
  const rows = await db.analysisRun.findMany({ where: { runId: r.runId } });
  assert(rows.length === 1, "one DB row");
  assert(rows[0].mode === "DEMO", "DEMO mode");
  assert(rows[0].graphSource === "planted", "planted source");
  assert(Math.abs(rows[0].riskScore - r.risk.total) < 0.05, "score matches");
  assert(rows[0].findingCount === r.agents.reduce((s, a) => s + a.findings.length, 0), "findings");
  assert(rows[0].prevHash === HISTORY_GENESIS, "genesis prev");
  assert(rows[0].recordHash.length === 64, "sha256 hex");
  results.create = { runId: r.runId, score: rows[0].riskScore };
}

/* ---- failed analysis does not create a record ---- */
{
  await resetAnalysisHistoryForTests();
  let threw = false;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: [] });
  } catch (e) {
    threw = e instanceof LedgerUploadRequiredError;
  }
  assert(threw, "ledger empty throws");
  const count = await db.analysisRun.count();
  assert(count === 0, "no history on failure");
  results.failedNoRecord = true;
}

/* ---- new analysis does not overwrite previous ---- */
{
  await resetAnalysisHistoryForTests();
  const a = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  await new Promise((r) => setTimeout(r, 15));
  const b = await runAnalysis("10-Q", "admin", { graphSource: "planted" });
  assert(a.runId !== b.runId, "distinct run ids");
  const rows = await listAnalysisHistory("planted");
  assert(rows.length === 2, "two retained");
  assert(rows.some((x) => x.runId === a.runId) && rows.some((x) => x.runId === b.runId), "both kept");
  results.noOverwrite = { n: rows.length };
}

/* ---- duplicate runId is idempotent (no field overwrite) ---- */
{
  await resetAnalysisHistoryForTests();
  const first = await recordAnalysisHistory({
    runId: "DUP-1",
    graphSource: "planted",
    reportType: "10-K",
    riskScore: 22,
    riskLevel: "Low",
    findingCount: 1,
    criticalCount: 0,
    highCount: 0,
    mediumCount: 1,
    lowCount: 0,
    infoCount: 0,
    transactionCount: 5,
    createdAt: "2025-01-01T00:00:00.000Z",
    snapshot: {
      band: "Low",
      confirmedAlerts: 0,
      noiseCount: 0,
      reportType: "10-K",
      criticalCount: 0,
      highCount: 0,
      mediumCount: 1,
      lowCount: 0,
      infoCount: 0,
    },
  });
  assert(first.ok, "first ok");
  const second = await recordAnalysisHistory({
    runId: "DUP-1",
    graphSource: "planted",
    reportType: "10-K",
    riskScore: 99,
    riskLevel: "Critical",
    findingCount: 99,
    criticalCount: 99,
    highCount: 0,
    mediumCount: 0,
    lowCount: 0,
    infoCount: 0,
    transactionCount: 5,
    createdAt: "2025-01-02T00:00:00.000Z",
    snapshot: {
      band: "Critical",
      confirmedAlerts: 9,
      noiseCount: 9,
      reportType: "10-K",
      criticalCount: 99,
      highCount: 0,
      mediumCount: 0,
      lowCount: 0,
      infoCount: 0,
    },
  });
  assert(second.ok && second.idempotentReuse, "idempotent reuse");
  const row = await db.analysisRun.findUnique({ where: { runId: "DUP-1" } });
  assert(row.riskScore === 22, "score not overwritten");
  assert(row.findingCount === 1, "findings not overwritten");
  results.idempotent = true;
}

/* ---- Demo / Ledger isolation (server-side query) ---- */
{
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "SYS-DEMO",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 70,
    findingCount: 10,
    criticalHighCount: 4,
    createdAt: "2025-01-01T00:00:00.000Z",
  });
  await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: sampleTxs,
    docs: [],
  });
  const demo = await getAnalysisHistoryView("planted");
  const ledger = await getAnalysisHistoryView("ledger");
  assert(demo.records.every((r) => r.graphSource === "planted"), "demo filter");
  assert(ledger.records.every((r) => r.graphSource === "ledger"), "ledger filter");
  assert(!ledger.records.some((r) => r.runId === "SYS-DEMO"), "ledger cannot see Systems Limited demo");
  assert(!ledger.riskTrend.some((p) => p.score === 70), "ledger chart excludes demo score");
  assert(parseGraphSourceParam("invalid") === null, "invalid mode rejected");
  results.isolation = { demo: demo.records.length, ledger: ledger.records.length };
}

/* ---- history survives "restart" (file still present; reconnect query) ---- */
{
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "RESTART-1",
    graphSource: "ledger",
    reportType: "10-K",
    riskTotal: 33,
    findingCount: 2,
    criticalHighCount: 0,
    createdAt: "2025-02-01T00:00:00.000Z",
  });
  assert(fs.existsSync(dbPath.replace(/\//g, path.sep)) || fs.existsSync(dbPath), "db file exists");
  await db.$disconnect();
  // Re-query via same client after reconnect
  await db.$connect();
  const after = await listAnalysisHistory("ledger");
  assert(after.length === 1 && after[0].runId === "RESTART-1", "survives reconnect");
  assert(after[0].riskTotal === 33, "score intact");
  results.restart = true;
}

/* ---- hash chain verification ---- */
{
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "H1",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 10,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-03-01T00:00:00.000Z",
  });
  await recordAnalysisHistoryLegacy({
    runId: "H2",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 20,
    findingCount: 2,
    criticalHighCount: 1,
    createdAt: "2025-03-02T00:00:00.000Z",
  });
  const ok = await verifyAnalysisHistoryChain("planted");
  assert(ok.valid && ok.checked === 2, "valid chain");

  // Tamper risk score
  await db.analysisRun.update({
    where: { runId: "H2" },
    data: { riskScore: 99 },
  });
  const badScore = await verifyAnalysisHistoryChain("planted");
  assert(!badScore.valid && badScore.failures.some((f) => f.includes("H2")), "score tamper detected");

  // Restore hash mismatch via snapshot tamper on fresh chain
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "S1",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 11,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-04-01T00:00:00.000Z",
  });
  await recordAnalysisHistoryLegacy({
    runId: "S2",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 12,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-04-02T00:00:00.000Z",
  });
  await db.analysisRun.update({
    where: { runId: "S2" },
    data: { snapshotJson: '{"tampered":true}' },
  });
  const badSnap = await verifyAnalysisHistoryChain("planted");
  assert(!badSnap.valid, "snapshot tamper detected");

  // Broken prev link
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "P1",
    graphSource: "ledger",
    reportType: "10-K",
    riskTotal: 5,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-05-01T00:00:00.000Z",
  });
  await recordAnalysisHistoryLegacy({
    runId: "P2",
    graphSource: "ledger",
    reportType: "10-K",
    riskTotal: 6,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-05-02T00:00:00.000Z",
  });
  await db.analysisRun.update({
    where: { runId: "P2" },
    data: { prevHash: "deadbeef" },
  });
  const badPrev = await verifyAnalysisHistoryChain("ledger");
  assert(
    !badPrev.valid && badPrev.failures.some((f) => f.includes("broken_prev_link")),
    "broken prev detected"
  );

  // Reorder detection: swap createdAt so chronological order breaks prevHash sequence
  await resetAnalysisHistoryForTests();
  await recordAnalysisHistoryLegacy({
    runId: "R1",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 1,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-06-01T00:00:00.000Z",
  });
  await recordAnalysisHistoryLegacy({
    runId: "R2",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 2,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-06-02T00:00:00.000Z",
  });
  const r1 = await db.analysisRun.findUnique({ where: { runId: "R1" } });
  const r2 = await db.analysisRun.findUnique({ where: { runId: "R2" } });
  await db.analysisRun.update({
    where: { runId: "R1" },
    data: { createdAt: r2.createdAt },
  });
  await db.analysisRun.update({
    where: { runId: "R2" },
    data: { createdAt: new Date(Date.parse(r1.createdAt.toISOString()) - 1000) },
  });
  const reordered = await verifyAnalysisHistoryChain("planted");
  assert(!reordered.valid, "reorder breaks chain relative to prevHash");

  results.chain = {
    valid: ok.valid,
    scoreTamper: !badScore.valid,
    snapTamper: !badSnap.valid,
    prevTamper: !badPrev.valid,
    reorder: !reordered.valid,
  };
}

/* ---- historical calculations ---- */
{
  await resetAnalysisHistoryForTests();
  const empty = await getAnalysisHistoryView("planted");
  assert(empty.riskTrend.length === 0 && !empty.comparison.available, "empty state");

  await recordAnalysisHistoryLegacy({
    runId: "C1",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 40,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-07-01T00:00:00.000Z",
  });
  const one = await getAnalysisHistoryView("planted");
  assert(one.riskTrend.length === 1 && !one.comparison.available, "one → no trend");

  await recordAnalysisHistoryLegacy({
    runId: "C2",
    graphSource: "planted",
    reportType: "10-K",
    riskTotal: 50,
    findingCount: 1,
    criticalHighCount: 0,
    createdAt: "2025-07-02T00:00:00.000Z",
  });
  const two = await getAnalysisHistoryView("planted");
  assert(two.comparison.available && two.comparison.absoluteChange === 10, "two compare");
  assert(two.comparison.percentChange === 25, "pct");

  results.calc = true;
}

await db.$disconnect();
console.log("OK test-database-history", JSON.stringify(results, null, 2));
