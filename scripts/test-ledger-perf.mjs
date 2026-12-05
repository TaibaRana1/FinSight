/**
 * Ledger upload performance + limit tests (large synthetic CSV).
 * Run: npm run test:ledger-perf
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const { parseLedgerCsv, parseLedgerCsvAsync } = await import(
  "../src/lib/finsight/ledger/csvImport.ts"
);
const {
  LEDGER_MAX_DATA_ROWS,
  LEDGER_MAX_FILE_BYTES,
  checkLedgerFileSize,
  rowCountLimitMessage,
} = await import("../src/lib/finsight/ledger/limits.ts");
const { parseLedgerFile } = await import("../src/lib/finsight/ledger/parseLedgerFile.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function buildCsv(n) {
  const lines = ["id,vendorId,vendorName,amount,date,approver,hourOfDay,isWeekend"];
  for (let i = 0; i < n; i++) {
    lines.push(
      `TX-${i},V-${i % 50},Vendor ${i % 50},${(100 + (i % 900)).toFixed(2)},2025-01-15,a.user,${10 + (i % 8)},false`
    );
  }
  return lines.join("\n");
}

const results = {};

/* Size guard */
{
  assert(checkLedgerFileSize(0) !== null);
  assert(checkLedgerFileSize(LEDGER_MAX_FILE_BYTES) === null);
  assert(checkLedgerFileSize(LEDGER_MAX_FILE_BYTES + 1)?.includes("too large"));
  results.sizeGuard = true;
}

/* Row-limit refuse — no truncation */
{
  const over = LEDGER_MAX_DATA_ROWS + 10;
  const csv = buildCsv(over);
  const r = parseLedgerCsv(csv);
  assert(r.limitExceeded === true, "must set limitExceeded");
  assert(!r.ok);
  assert(r.valid.length === 0, "must not import any rows when over limit");
  assert(r.totalRows === over, "must report full row count");
  assert(r.message === rowCountLimitMessage(over) || r.message?.includes("exceeds"));
  results.rowLimitRefuse = { rows: over, valid: r.valid.length };
}

/* Accuracy at scale (under limit) */
{
  const n = Math.min(5_000, LEDGER_MAX_DATA_ROWS);
  const csv = buildCsv(n);
  // inject one duplicate + one bad amount
  const lines = csv.split("\n");
  lines.push(`TX-0,V-99,Dup,50,2025-01-16,a.user,11,false`); // dup of first
  lines.push(`TX-BADAMT,V-1,X,not-a-number,2025-01-16,a.user,11,false`);
  const tainted = lines.join("\n");

  const t0 = performance.now();
  const r = parseLedgerCsv(tainted);
  const ms = performance.now() - t0;
  assert(r.ok);
  assert(r.valid.length === n, `expected ${n} valid, got ${r.valid.length}`);
  assert(r.rejected.some((x) => x.reason === "duplicate_id"));
  assert(r.rejected.some((x) => x.reason === "invalid_amount"));
  assert(r.totalRows === n + 2);
  results.accuracy5k = {
    rows: r.totalRows,
    valid: r.valid.length,
    rejected: r.rejected.length,
    ms: Math.round(ms),
  };
}

/* Benchmark sizes */
{
  const sizes = [1_000, 5_000, 10_000, Math.min(20_000, LEDGER_MAX_DATA_ROWS)];
  const bench = [];
  for (const n of sizes) {
    const csv = buildCsv(n);
    const bytes = Buffer.byteLength(csv, "utf8");
    const t0 = performance.now();
    const sync = parseLedgerCsv(csv);
    const syncMs = performance.now() - t0;
    assert(sync.valid.length === n);

    let progressTicks = 0;
    const t1 = performance.now();
    const asyncR = await parseLedgerCsvAsync(csv, {
      onProgress: () => {
        progressTicks += 1;
      },
    });
    const asyncMs = performance.now() - t1;
    assert(asyncR.valid.length === n);
    assert(progressTicks > 0 || n < 400, "async should report progress for large files");

    bench.push({
      rows: n,
      bytes,
      syncMs: Math.round(syncMs),
      asyncMs: Math.round(asyncMs),
      rowsPerSecSync: Math.round(n / (syncMs / 1000)),
      progressTicks,
    });
  }
  results.benchmark = bench;
}

/* parseLedgerFile size refuse before parse */
{
  const fake = {
    name: "huge.csv",
    type: "text/csv",
    size: LEDGER_MAX_FILE_BYTES + 1000,
    text: async () => {
      throw new Error("should not read body when size exceeds limit");
    },
    arrayBuffer: async () => {
      throw new Error("should not read body when size exceeds limit");
    },
  };
  const r = await parseLedgerFile(fake);
  assert(r.limitExceeded);
  assert(r.valid.length === 0);
  results.fileApiSizeRefuse = true;
}

/* Async CSV yields during incremental scan (parsing phase), not only validation */
{
  const { parseCsvTextAsync, parseCsvText, iterateCsvRecords } = await import(
    "../src/lib/finsight/ledger/csvImport.ts"
  );
  const n = 1200;
  const csv = buildCsv(n);
  let parsePhaseTicks = 0;
  let validatePhaseTicks = 0;
  await parseLedgerCsvAsync(csv, {
    onProgress: (p) => {
      if (p.phase === "parsing") parsePhaseTicks += 1;
      if (p.phase === "validating") validatePhaseTicks += 1;
    },
  });
  assert(parsePhaseTicks > 0, "async CSV must yield progress during parsing/scan");
  assert(validatePhaseTicks > 0, "async CSV must yield progress during validating");

  // Equivalence: async scan matches sync scan
  const sync = parseCsvText(csv);
  const asyncSplit = await parseCsvTextAsync(csv);
  assert(asyncSplit.headers.join("|") === sync.headers.join("|"));
  assert(asyncSplit.rows.length === sync.rows.length);
  assert(asyncSplit.rows[0].join("|") === sync.rows[0].join("|"));
  assert(asyncSplit.rows[n - 1].join("|") === sync.rows[n - 1].join("|"));

  // Incremental scanner emits header + n data records (no prebuilt lines[])
  let emitted = 0;
  for (const _ of iterateCsvRecords(csv)) emitted += 1;
  assert(emitted === n + 1, `expected ${n + 1} records, got ${emitted}`);
  results.asyncParseYields = { parsePhaseTicks, validatePhaseTicks, rows: n, emitted };
}

/* Known File.size skips TextEncoder re-measure (no second full buffer copy) */
{
  const csv = buildCsv(50);
  let textCalls = 0;
  const OrigTE = globalThis.TextEncoder;
  let encodeCalls = 0;
  class CountingTE {
    encode(input) {
      encodeCalls += 1;
      return new OrigTE().encode(input);
    }
  }
  globalThis.TextEncoder = CountingTE;
  try {
    const fake = {
      name: "ok.csv",
      type: "text/csv",
      size: Buffer.byteLength(csv, "utf8"),
      text: async () => {
        textCalls += 1;
        return csv;
      },
      arrayBuffer: async () => {
        throw new Error("csv path should use text()");
      },
    };
    const r = await parseLedgerFile(fake);
    assert(r.ok && r.valid.length === 50);
    assert(textCalls === 1);
    assert(encodeCalls === 0, "must not TextEncoder-copy when File.size already validated");
    results.noDoubleEncode = true;
  } finally {
    globalThis.TextEncoder = OrigTE;
  }
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("\nLedger performance tests passed.");
