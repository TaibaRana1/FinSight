/**
 * Ledger Excel (.xlsx) import tests — validation shared with CSV via parseLedgerTable.
 * Run: npm run test:ledger-xlsx
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { parseLedgerXlsx, parseLedgerXlsxAsync, buildLedgerXlsxBuffer } = await import(
  "../src/lib/finsight/ledger/excelImport.ts"
);
const { parseLedgerCsv } = await import("../src/lib/finsight/ledger/csvImport.ts");
const { parseLedgerFile, detectLedgerFileKind } = await import(
  "../src/lib/finsight/ledger/parseLedgerFile.ts"
);
const {
  canUseExcelSheetWorker,
  canUseNodeExcelWorker,
  extractLedgerSheetTableAsync,
} = await import("../src/lib/finsight/ledger/excelSheetWorkerHost.ts");
const { LEDGER_MAX_DATA_ROWS } = await import("../src/lib/finsight/ledger/limits.ts");
const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");

function copyBuf(u8) {
  return u8.slice(0);
}

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const results = {};

/* detect kind */
{
  assert(detectLedgerFileKind("ledger.xlsx") === "xlsx");
  assert(detectLedgerFileKind("ledger.CSV") === "csv");
  assert(detectLedgerFileKind("notes.txt") === "unknown");
}

/* Valid Excel — same outcomes as equivalent CSV */
{
  const aoa = [
    ["id", "vendorId", "vendorName", "amount", "approver", "hourOfDay", "isWeekend"],
    ["TX-X1", "V-A", "Alpha", 500, "j.doe", 10, false],
    ["TX-X2", "V-A", "Alpha", 520, "j.doe", 11, false],
    ["TX-X3", "V-B", "Beta", 480, "a.smith", 9, true],
  ];
  const buf = buildLedgerXlsxBuffer(aoa);
  const r = parseLedgerXlsx(buf);
  assert(r.ok && !r.malformed, "valid xlsx should parse");
  assert(r.valid.length === 3);
  assert(r.rejected.length === 0);
  assert(r.valid[0].id === "TX-X1" && r.valid[0].amount === 500);
  assert(r.valid[2].isWeekend === true);

  const csv = parseLedgerCsv(
    `id,vendorId,vendorName,amount,approver,hourOfDay,isWeekend
TX-X1,V-A,Alpha,500,j.doe,10,false
TX-X2,V-A,Alpha,520,j.doe,11,false
TX-X3,V-B,Beta,480,a.smith,9,true
`
  );
  assert(csv.valid.length === r.valid.length, "xlsx and csv valid counts match");
  assert(csv.valid.map((t) => t.id).join() === r.valid.map((t) => t.id).join());
  results.valid = r.valid.length;
}

/* Missing required columns */
{
  const r = parseLedgerXlsx(buildLedgerXlsxBuffer([["foo", "bar"], [1, 2]]));
  assert(!r.ok);
  assert(r.message?.includes("Missing required"));
  assert(r.valid.length === 0);
}

/* Invalid amounts / missing fields / bad ids */
{
  const r = parseLedgerXlsx(
    buildLedgerXlsxBuffer([
      ["id", "vendorId", "amount"],
      ["TX-1", "V-1", "abc"],
      ["", "V-1", 10],
      ["TX-2", "", 20],
      ["TX-3", "V-2", 30],
      ["TX-bad id!", "V-2", 40],
      ["TX-4", "V-bad!", 50],
    ])
  );
  assert(r.valid.length === 1 && r.valid[0].id === "TX-3");
  const reasons = new Set(r.rejected.map((x) => x.reason));
  assert(reasons.has("invalid_amount"));
  assert(reasons.has("missing_id"));
  assert(reasons.has("missing_vendor_id"));
  assert(reasons.has("invalid_id"));
  assert(reasons.has("invalid_vendor_id"));
  results.rejects = [...reasons].sort();
}

/* Duplicates — first wins */
{
  const r = parseLedgerXlsx(
    buildLedgerXlsxBuffer([
      ["id", "vendorId", "amount"],
      ["TX-DUP", "V-1", 10],
      ["TX-DUP", "V-2", 99],
      ["TX-OK", "V-3", 5],
    ])
  );
  assert(r.valid.length === 2);
  assert(r.valid.find((t) => t.id === "TX-DUP")?.amount === 10);
  assert(r.rejected.some((x) => x.reason === "duplicate_id"));
  assert(r.duplicateIds.includes("TX-DUP"));
  results.duplicates = r.duplicateIds;
}

/* Empty spreadsheet */
{
  const emptyBook = parseLedgerXlsx(buildLedgerXlsxBuffer([]));
  assert(!emptyBook.ok && emptyBook.malformed);

  const headerOnly = parseLedgerXlsx(buildLedgerXlsxBuffer([["id", "vendorId", "amount"]]));
  assert(!headerOnly.ok);
  assert(headerOnly.valid.length === 0);
  assert(headerOnly.message?.includes("no data rows") || headerOnly.totalRows === 0);
  results.empty = true;
}

/* Optional missing fields → neutral (same as CSV) */
{
  const r = parseLedgerXlsx(buildLedgerXlsxBuffer([["id", "vendorId", "amount"], ["TX-A", "V-A", 100]]));
  assert(r.ok && r.valid.length === 1);
  const t = r.valid[0];
  assert(t.vendorName === "V-A");
  assert(t.hourOfDay === 12 && t.isWeekend === false);
}

/* parseLedgerFile dispatch + pipeline (validated only, no planted fallback) */
{
  const buf = buildLedgerXlsxBuffer([
    ["id", "vendorId", "vendorName", "amount"],
    ["TX-XL-1", "V-UP", "Upload Co", 1000],
    ["TX-XL-2", "V-UP", "Upload Co", 1100],
    ["TX-XL-3", "V-UP", "Upload Co", 1200],
    ["TX-XL-4", "V-OT", "Other", 900],
  ]);
  const file = {
    name: "upload.xlsx",
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    text: async () => {
      throw new Error("should not read xlsx as text");
    },
    arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength),
  };
  const parsed = await parseLedgerFile(file);
  assert(parsed.ok && parsed.valid.length === 4);

  const analysis = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: parsed.valid,
  });
  assert(analysis.transactionSource === "ledger");
  assert(analysis.structured.points.every((p) => p.id.startsWith("TX-XL-")));
  assert(!analysis.structured.points.some((p) => /^TX-10\d\d$/.test(p.id)));

  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo.transactions.length === TRANSACTIONS.length);
  assert(!demo.structured.points.some((p) => p.id.startsWith("TX-XL-")));

  results.pipeline = {
    uploaded: analysis.transactions.length,
    demoPoints: demo.structured.points.length,
  };
}

/* Main-thread fallback still validates correctly */
{
  const buf = buildLedgerXlsxBuffer([
    ["id", "vendorId", "amount"],
    ["TX-MAIN-1", "V-1", 10],
    ["TX-MAIN-2", "V-2", 20],
  ]);
  const r = await parseLedgerXlsxAsync(copyBuf(buf), { forceMainThread: true });
  assert(r.ok && r.valid.length === 2);
  assert(r.sheetExtractMode === "main", "forceMainThread must report mode=main");
  results.mainFallback = r.sheetExtractMode;
}

/* Off-thread worker (Node worker_threads) — SheetJS not on the test main thread */
{
  assert(canUseNodeExcelWorker() === true, "Node tests should see worker_threads");
  assert(canUseExcelSheetWorker() === true);

  const n = 2500;
  const aoa = [["id", "vendorId", "vendorName", "amount", "approver", "hourOfDay", "isWeekend"]];
  for (let i = 0; i < n; i++) {
    aoa.push([`TX-W${i}`, `V-${i % 40}`, `Vendor ${i % 40}`, 100 + (i % 50), "a.user", 10 + (i % 8), false]);
  }
  const buf = buildLedgerXlsxBuffer(aoa);
  let progressTicks = 0;
  const t0 = performance.now();
  const r = await parseLedgerXlsxAsync(copyBuf(buf), {
    onProgress: () => {
      progressTicks += 1;
    },
  });
  const ms = performance.now() - t0;
  assert(r.sheetExtractMode === "worker", `expected worker extract, got ${r.sheetExtractMode}`);
  assert(r.ok && r.valid.length === n, `expected ${n} valid, got ${r.valid.length}`);
  assert(progressTicks > 0, "worker path must report progress");
  assert(r.valid[0].id === "TX-W0" && r.valid[n - 1].id === `TX-W${n - 1}`);
  results.largeWorker = {
    rows: n,
    valid: r.valid.length,
    mode: r.sheetExtractMode,
    progressTicks,
    ms: Math.round(ms),
  };
}

/* Large Excel — sync + async equivalence; no truncation under limit */
{
  const n = 4000;
  const aoa = [["id", "vendorId", "amount"]];
  for (let i = 0; i < n; i++) {
    aoa.push([`TX-L${i}`, `V-${i % 25}`, (50 + (i % 100)).toFixed(2)]);
  }
  // inject one bad + one dup
  aoa.push(["TX-L0", "V-99", "1"]); // dup
  aoa.push(["TX-BAD", "V-1", "nope"]);

  const buf = buildLedgerXlsxBuffer(aoa);
  const sync = parseLedgerXlsx(copyBuf(buf));
  const asyncR = await parseLedgerXlsxAsync(copyBuf(buf));
  assert(sync.valid.length === n);
  assert(asyncR.valid.length === n);
  assert(sync.rejected.some((x) => x.reason === "duplicate_id"));
  assert(asyncR.rejected.some((x) => x.reason === "invalid_amount"));
  assert(sync.totalRows === n + 2 && asyncR.totalRows === n + 2);
  assert(n + 2 <= LEDGER_MAX_DATA_ROWS);
  results.largeEquiv = {
    rows: sync.totalRows,
    valid: sync.valid.length,
    asyncMode: asyncR.sheetExtractMode,
  };
}

/* Cancellation terminates in-flight extract */
{
  const n = 6000;
  const aoa = [["id", "vendorId", "amount"]];
  for (let i = 0; i < n; i++) aoa.push([`TX-C${i}`, "V-1", 10]);
  const buf = buildLedgerXlsxBuffer(aoa);
  const ac = new AbortController();
  const pending = parseLedgerXlsxAsync(copyBuf(buf), { signal: ac.signal });
  ac.abort();
  let cancelled = false;
  try {
    await pending;
  } catch (e) {
    cancelled = e instanceof Error && e.name === "AbortError";
  }
  assert(cancelled, "abort must reject with AbortError");
  results.cancel = true;
}

/* extractLedgerSheetTableAsync mode reporting */
{
  const buf = buildLedgerXlsxBuffer([
    ["id", "vendorId", "amount"],
    ["TX-E1", "V-1", 5],
  ]);
  const workerOut = await extractLedgerSheetTableAsync(copyBuf(buf));
  assert(workerOut.mode === "worker" && workerOut.ok);
  const mainOut = await extractLedgerSheetTableAsync(copyBuf(buf), { forceMainThread: true });
  assert(mainOut.mode === "main" && mainOut.ok);
  results.extractModes = { worker: workerOut.mode, main: mainOut.mode };
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("\nAll ledger Excel tests passed.");
