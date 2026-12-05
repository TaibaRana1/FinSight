/**
 * Ledger CSV import / validation tests.
 * Run: npm run test:ledger-csv
 */
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const {
  parseLedgerCsv,
  parseLedgerCsvAsync,
  parseCsvText,
  parseCsvTextAsync,
  splitCsvLine,
  LEDGER_CSV_TEMPLATE,
  LEDGER_UPLOAD_REQUIRED_MESSAGE,
} = await import("../src/lib/finsight/ledger/csvImport.ts");
const { runAnalysis, sanitizeLedgerTransactions } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

const results = {};

/* splitCsvLine quotes */
{
  assert(splitCsvLine('a,"b,c",d').join("|") === "a|b,c|d");
  assert(splitCsvLine('a,"b""c",d').join("|") === 'a|b"c|d');
}

/* Valid CSV / template */
{
  const r = parseLedgerCsv(LEDGER_CSV_TEMPLATE);
  assert(r.ok && !r.malformed);
  assert(r.valid.length === 3);
  assert(r.rejected.length === 0);
  assert(r.valid[0].id === "TX-1001" && r.valid[0].vendorId === "V-100" && r.valid[0].amount === 1250);
  results.valid = r.valid.length;
}

/* Missing required columns */
{
  const r = parseLedgerCsv("foo,bar\n1,2\n");
  assert(!r.ok);
  assert(r.message?.includes("Missing required"));
  assert(r.valid.length === 0);
}

/* Invalid amounts / missing ids / missing vendor */
{
  const csv = `id,vendorId,amount
TX-1,V-1,abc
,V-1,10
TX-2,,20
TX-3,V-2,30
TX-bad id!,V-2,40
TX-4,V-bad!,50
`;
  const r = parseLedgerCsv(csv);
  assert(r.valid.length === 1 && r.valid[0].id === "TX-3");
  const reasons = r.rejected.map((x) => x.reason);
  assert(reasons.includes("invalid_amount"));
  assert(reasons.includes("missing_id"));
  assert(reasons.includes("missing_vendor_id"));
  assert(reasons.includes("invalid_id"));
  assert(reasons.includes("invalid_vendor_id"));
  results.rejects = reasons.sort();
}

/* Optional missing fields → neutral / empty, not invented */
{
  const r = parseLedgerCsv(`id,vendorId,amount
TX-A,V-A,100
`);
  assert(r.ok && r.valid.length === 1);
  const t = r.valid[0];
  assert(t.vendorName === "V-A", "vendorName falls back to vendorId only");
  assert(t.date === "" && t.category === "" && t.department === "" && t.approver === "");
  assert(t.hourOfDay === 12 && t.isWeekend === false);
  assert(!("plantedTag" in t) || t.plantedTag === undefined);
}

/* Empty CSV */
{
  const r = parseLedgerCsv("   ");
  assert(r.malformed && !r.ok && r.valid.length === 0);
}

/* Malformed / header only */
{
  const r = parseLedgerCsv("id,vendorId,amount\n");
  assert(!r.ok);
  assert(r.valid.length === 0);
  assert(r.totalRows === 0 || r.message);
}

/* Duplicate ids — first wins */
{
  const r = parseLedgerCsv(`id,vendorId,amount
TX-DUP,V-1,10
TX-DUP,V-2,99
TX-OK,V-3,5
`);
  assert(r.valid.length === 2);
  assert(r.valid.find((t) => t.id === "TX-DUP")?.amount === 10, "first duplicate kept");
  assert(r.rejected.some((x) => x.reason === "duplicate_id"));
  assert(r.duplicateIds.includes("TX-DUP"));
  results.duplicates = r.duplicateIds;
}

/* Large CSV */
{
  const lines = ["id,vendorId,vendorName,amount"];
  for (let i = 0; i < 1200; i++) {
    lines.push(`TX-L${i},V-${i % 40},Vendor ${i % 40},${100 + (i % 50)}.${i % 10}`);
  }
  const r = parseLedgerCsv(lines.join("\n"));
  assert(r.ok && r.valid.length === 1200);
  results.large = r.valid.length;
}

/* CRLF line endings + BOM */
{
  const csv =
    "\uFEFFid,vendorId,amount\r\nTX-CRLF-1,V-1,10\r\nTX-CRLF-2,V-2,20\r\n";
  const table = parseCsvText(csv);
  assert(table.headers.join("|") === "id|vendorId|amount");
  assert(table.rows.length === 2);
  assert(table.rows[0].join("|") === "TX-CRLF-1|V-1|10");
  const r = parseLedgerCsv(csv);
  assert(r.ok && r.valid.length === 2);
  results.crlfBom = r.valid.length;
}

/* Multiline quoted fields (newline inside quotes) + escaped quotes */
{
  const csv = [
    "id,vendorId,amount,note",
    'TX-ML-1,V-1,100,"line1',
    'line2 with ""quotes"""',
    "TX-ML-2,V-2,200,plain",
    'TX-ML-3,V-3,300,"a,b,c"',
  ].join("\n");
  const table = parseCsvText(csv);
  assert(table.rows.length === 3, `expected 3 data rows, got ${table.rows.length}`);
  assert(table.rows[0][0] === "TX-ML-1");
  assert(table.rows[0][3] === 'line1\nline2 with "quotes"');
  assert(table.rows[1][0] === "TX-ML-2");
  assert(table.rows[2][3] === "a,b,c");

  const asyncTable = await parseCsvTextAsync(csv);
  assert(asyncTable.rows.length === table.rows.length);
  assert(asyncTable.rows[0][3] === table.rows[0][3]);

  const r = parseLedgerCsv(csv);
  assert(r.ok && r.valid.length === 3);
  assert(r.valid.map((t) => t.id).join(",") === "TX-ML-1,TX-ML-2,TX-ML-3");
  results.multilineQuoted = {
    rows: table.rows.length,
    note: table.rows[0][3],
    valid: r.valid.length,
  };
}

/* Large async parse — progress + no truncation + sync/async equivalence */
{
  const n = 5000;
  const lines = ["id,vendorId,vendorName,amount"];
  for (let i = 0; i < n; i++) {
    lines.push(`TX-A${i},V-${i % 40},Vendor ${i % 40},${(100 + (i % 50)).toFixed(2)}`);
  }
  const csv = lines.join("\n");
  let parseTicks = 0;
  const asyncR = await parseLedgerCsvAsync(csv, {
    onProgress: (p) => {
      if (p.phase === "parsing") parseTicks += 1;
    },
  });
  const syncR = parseLedgerCsv(csv);
  assert(asyncR.ok && asyncR.valid.length === n);
  assert(syncR.valid.length === n);
  assert(asyncR.valid[0].id === syncR.valid[0].id);
  assert(asyncR.valid[n - 1].id === syncR.valid[n - 1].id);
  assert(asyncR.rejected.length === syncR.rejected.length);
  assert(parseTicks > 0, "large async parse must report parsing progress");
  results.largeAsync = { rows: n, parseTicks, valid: asyncR.valid.length };
}

/* Uploaded records reach analysis — no planted leakage */
{
  const parsed = parseLedgerCsv(`id,vendorId,vendorName,amount,approver,hourOfDay,isWeekend
TX-UP-1,V-UP-A,Upload Alpha,500,j.doe,10,false
TX-UP-2,V-UP-A,Upload Alpha,520,j.doe,11,false
TX-UP-3,V-UP-B,Upload Beta,480,a.smith,9,false
TX-UP-4,V-UP-B,Upload Beta,510,a.smith,14,false
TX-UP-5,V-UP-C,Upload Gamma,49000,a.smith,22,true
`);
  assert(parsed.valid.length === 5);
  const analysis = await runAnalysis("10-K", "admin", {
    graphSource: "ledger",
    transactions: parsed.valid,
  });
  assert(analysis.transactionSource === "ledger");
  assert(analysis.transactions.length === 5);
  assert(analysis.structured.points.length === 5);
  assert(analysis.structured.points.every((p) => p.id.startsWith("TX-UP-")));
  assert(!analysis.structured.points.some((p) => /^TX-10\d\d$/.test(p.id)), "no planted TX ids");
  assert(analysis.graph.edges.filter((e) => e.kind === "payment").every((e) => e.source === "SYS"));
  assert(analysis.ledgerGraphMeta.paymentEvidence);
  const evidenceTx = Object.values(analysis.ledgerGraphMeta.paymentEvidence).flat();
  assert(evidenceTx.every((id) => id.startsWith("TX-UP-")));

  const agentTx = analysis.agents
    .flatMap((a) => a.findings.flatMap((f) => f.evidenceRefs))
    .filter((id) => id.startsWith("TX-"));
  assert(agentTx.every((id) => id.startsWith("TX-UP-")), "agent TX evidence from upload only");

  // Empty upload path — refuse; do not run DBSCAN/agents/graph
  const { LedgerUploadRequiredError, LEDGER_UPLOAD_REQUIRED_MESSAGE } = await import(
    "../src/lib/finsight/engine/orchestrator.ts"
  );
  let emptyErr = null;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger", transactions: [] });
  } catch (e) {
    emptyErr = e;
  }
  assert(emptyErr instanceof LedgerUploadRequiredError);
  assert(emptyErr.message === LEDGER_UPLOAD_REQUIRED_MESSAGE);

  // Demo isolation
  const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
  assert(demo.transactions.length === TRANSACTIONS.length);
  assert(!demo.structured.points.some((p) => p.id.startsWith("TX-UP-")));

  results.pipeline = {
    uploaded: analysis.transactions.length,
    graphPayments: analysis.ledgerGraphMeta.paymentEdgeCount,
    demoPoints: demo.structured.points.length,
    emptyRefused: true,
  };
}

/* No automatic demo fallback when ledger omits transactions */
{
  const { LedgerUploadRequiredError } = await import("../src/lib/finsight/engine/orchestrator.ts");
  let bareErr = null;
  try {
    await runAnalysis("10-K", "admin", { graphSource: "ledger" });
  } catch (e) {
    bareErr = e;
  }
  assert(bareErr instanceof LedgerUploadRequiredError, "omitted txs must refuse, not use planted");
}

/* Idle message + sanitize empty → API-equivalent guard */
{
  assert(
    LEDGER_UPLOAD_REQUIRED_MESSAGE ===
      "Please upload a valid ledger CSV or Excel (.xlsx) file to begin analysis."
  );
  assert(sanitizeLedgerTransactions([]).length === 0);
  assert(sanitizeLedgerTransactions([{ id: "x", vendorId: "", amount: 1 }]).length === 0);
  results.idleGuard = { message: LEDGER_UPLOAD_REQUIRED_MESSAGE };
}

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("\nAll ledger CSV tests passed.");
