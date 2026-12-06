/**
 * History snapshot reproducibility metadata (no Prisma schema change).
 * Run: npx tsx scripts/test-history-fingerprint.mjs
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

process.env.DATABASE_URL =
  process.env.DATABASE_URL || "file:./.data/test-history-fingerprint.db";
process.env.LEDGER_ENCRYPTION_KEY =
  process.env.LEDGER_ENCRYPTION_KEY || "ci-ledger-encryption-key-32chars!!";
process.env.CI = "true";

const { runAnalysis, fingerprintTransactions } = await import(
  "../src/lib/finsight/engine/orchestrator.ts"
);
const { getAnalysisHistoryView } = await import(
  "../src/lib/finsight/engine/analysis-history.ts"
);
const { db } = await import("../src/lib/db.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const { execSync } = await import("node:child_process");
execSync("npx prisma db push --accept-data-loss --skip-generate", {
  stdio: "inherit",
  env: process.env,
});

const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
assert(demo.historyPersisted?.ok === true, "demo history should persist");

const ledgerCsv = [
  {
    id: "TX-FP-1",
    vendorId: "V-1",
    vendorName: "Acme",
    amount: 100,
    date: "2025-01-01",
    approver: "a",
    hourOfDay: 10,
    isWeekend: false,
  },
  {
    id: "TX-FP-2",
    vendorId: "V-2",
    vendorName: "Beta",
    amount: 200,
    date: "2025-01-02",
    approver: "b",
    hourOfDay: 11,
    isWeekend: false,
  },
  {
    id: "TX-FP-3",
    vendorId: "V-3",
    vendorName: "Gamma",
    amount: 300,
    date: "2025-01-03",
    approver: "c",
    hourOfDay: 12,
    isWeekend: false,
  },
  {
    id: "TX-FP-4",
    vendorId: "V-4",
    vendorName: "Delta",
    amount: 400,
    date: "2025-01-04",
    approver: "d",
    hourOfDay: 13,
    isWeekend: false,
  },
];

const expectedFp = fingerprintTransactions(ledgerCsv);
const ledger = await runAnalysis("10-K", "admin", {
  graphSource: "ledger",
  transactions: ledgerCsv,
  ledgerFileName: "fingerprint-demo.csv",
});
assert(ledger.historyPersisted?.ok === true, "ledger history should persist");

const rows = await db.analysisRun.findMany({ orderBy: { createdAt: "desc" }, take: 5 });
const ledgerRow = rows.find((r) => r.runId === ledger.runId);
const demoRow = rows.find((r) => r.runId === demo.runId);
assert(ledgerRow, "ledger AnalysisRun missing");
assert(demoRow, "demo AnalysisRun missing");

const ledgerSnap = JSON.parse(ledgerRow.snapshotJson);
const demoSnap = JSON.parse(demoRow.snapshotJson);

assert(ledgerSnap.inputFingerprint === expectedFp, "ledger fingerprint mismatch");
assert(ledgerSnap.inputSource === "ledger_ephemeral", "expected ledger_ephemeral source");
assert(ledgerSnap.fileName === "fingerprint-demo.csv", "fileName not stored");
assert(demoSnap.inputSource === "planted", "demo source planted");
assert(demoSnap.fileName === "demo-planted-corpus", "demo fileName label");
assert(typeof demoSnap.inputFingerprint === "string" && demoSnap.inputFingerprint.length > 0, "demo fp");

const view = await getAnalysisHistoryView("ledger");
assert(view.databaseAvailable, "history view available");

console.log(
  JSON.stringify(
    {
      ok: true,
      demoRun: demo.runId,
      ledgerRun: ledger.runId,
      ledgerFp: ledgerSnap.inputFingerprint,
      demoFp: demoSnap.inputFingerprint,
    },
    null,
    2
  )
);
console.log("PASS history fingerprint");
