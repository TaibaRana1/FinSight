/**
 * Benchmark CSV text → table parse (memory + time).
 * Run: node --expose-gc ./node_modules/tsx/dist/cli.mjs scripts/bench-csv-incremental.mjs
 *   or: npx tsx scripts/bench-csv-incremental.mjs
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { parseCsvText, parseCsvTextAsync } = await import(
  "../src/lib/finsight/ledger/csvImport.ts"
);

function buildCsv(n) {
  const lines = ["id,vendorId,vendorName,amount,date,approver,hourOfDay,isWeekend"];
  for (let i = 0; i < n; i++) {
    lines.push(
      `TX-${i},V-${i % 50},Vendor ${i % 50},${(100 + (i % 900)).toFixed(2)},2025-01-15,a.user,${10 + (i % 8)},false`
    );
  }
  return lines.join("\n");
}

function heapMB() {
  return Math.round((process.memoryUsage().heapUsed / 1024 / 1024) * 100) / 100;
}

function maybeGc() {
  if (typeof globalThis.gc === "function") globalThis.gc();
}

const label = process.env.BENCH_LABEL ?? "run";
const sizes = [5_000, 10_000, 20_000];
const runs = [];

for (const n of sizes) {
  const csv = buildCsv(n);
  const bytes = Buffer.byteLength(csv, "utf8");

  maybeGc();
  const heap0 = process.memoryUsage().heapUsed;
  const t0 = performance.now();
  const sync = parseCsvText(csv);
  const syncMs = performance.now() - t0;
  const heap1 = process.memoryUsage().heapUsed;

  maybeGc();
  const heap2 = process.memoryUsage().heapUsed;
  const t1 = performance.now();
  const asyncR = await parseCsvTextAsync(csv);
  const asyncMs = performance.now() - t1;
  const heap3 = process.memoryUsage().heapUsed;

  runs.push({
    rows: n,
    bytes,
    syncMs: Math.round(syncMs * 100) / 100,
    asyncMs: Math.round(asyncMs * 100) / 100,
    syncHeapDeltaMB: Math.round(((heap1 - heap0) / 1024 / 1024) * 100) / 100,
    asyncHeapDeltaMB: Math.round(((heap3 - heap2) / 1024 / 1024) * 100) / 100,
    heapAfterSyncMB: Math.round((heap1 / 1024 / 1024) * 100) / 100,
    heapAfterAsyncMB: Math.round((heap3 / 1024 / 1024) * 100) / 100,
    syncRows: sync.rows.length,
    asyncRows: asyncR.rows.length,
  });
}

console.log(JSON.stringify({ label, heapNowMB: heapMB(), gc: typeof globalThis.gc === "function", runs }, null, 2));
