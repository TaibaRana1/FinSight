/**
 * Secure ledger persistence — isolation, unauthorized access, deletion, analysis link.
 * Run: npm run test:ledger-persistence
 */
import path from "path";
import fs from "fs";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const dataDir = path.join(root, ".data");
fs.mkdirSync(dataDir, { recursive: true });
const dbPath = path.join(dataDir, "test-ledger-persistence.db").replace(/\\/g, "/");

process.env.DATABASE_URL = `file:${dbPath}`;
process.env.LEDGER_ENCRYPTION_KEY = "test-ledger-encryption-key-32chars!!";
// Persistence unit tests run with bootstrap open (unset) unless a case sets it.
delete process.env.LEDGER_BOOTSTRAP_SECRET;
process.env.NODE_ENV = "test";

// Fresh DB file for isolation
try {
  fs.unlinkSync(dbPath);
} catch {
  /* ok */
}

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

// Ensure Prisma client matches schema
import { execSync } from "child_process";
execSync("npx prisma generate", { stdio: "inherit", env: process.env });
execSync("npx prisma db push --accept-data-loss --skip-generate", {
  stdio: "inherit",
  env: process.env,
});

const {
  createCompany,
  persistLedgerUpload,
  listLedgerUploads,
  getLedgerUpload,
  deleteLedgerUpload,
  authenticateCompany,
  linkAnalysisToUpload,
  getUploadIdsForRun,
  __dangerouslyResetLedgerStoreForTests,
  LedgerAccessError,
  LedgerValidationError,
} = await import("../src/lib/finsight/ledger/persistence/store.ts");
const {
  encryptLedgerPayload,
  decryptLedgerPayload,
  LEDGER_ENCRYPTION_KEY_MIN_LEN,
  secretsEqual,
} = await import("../src/lib/finsight/ledger/persistence/crypto.ts");
const { assertLedgerBootstrapAuthorized, LEDGER_BOOTSTRAP_HEADER } = await import(
  "../src/lib/finsight/ledger/persistence/bootstrapAuth.ts"
);
const { extractCompanyToken } = await import("../src/lib/finsight/ledger/persistence/httpAuth.ts");
const { db } = await import("../src/lib/db.ts");
const { runAnalysis } = await import("../src/lib/finsight/engine/orchestrator.ts");
const { TRANSACTIONS } = await import("../src/lib/finsight/data/transactions.ts");
const { LEDGER_MAX_FILE_BYTES } = await import("../src/lib/finsight/ledger/limits.ts");

await __dangerouslyResetLedgerStoreForTests();

const results = {};

function tx(partial) {
  return {
    id: "TX-P1",
    date: "2025-01-01",
    vendorId: "V-1",
    vendorName: "Vendor",
    amount: 100,
    category: "Ops",
    department: "Ops",
    approver: "a.user",
    hourOfDay: 10,
    isWeekend: false,
    ...partial,
  };
}

/* Create two companies */
const coA = await createCompany("Alpha Corp");
const coB = await createCompany("Beta LLC");
assert(coA.apiToken.startsWith("fs_") && coB.apiToken.startsWith("fs_"));
assert(coA.companyId !== coB.companyId);

const authA = await authenticateCompany(coA.apiToken);
assert(authA.id === coA.companyId);
let unauth = false;
try {
  await authenticateCompany("fs_invalid_token_xxxxxxxxxxxx");
} catch (e) {
  unauth = e instanceof LedgerAccessError && e.status === 401;
}
assert(unauth, "bad token must 401");

/* Persist uploads */
const uploadA = await persistLedgerUpload(coA.companyId, {
  fileName: "alpha.csv",
  contentType: "csv",
  byteSize: 1200,
  transactions: [
    tx({ id: "TX-A1", amount: 500 }),
    tx({ id: "TX-A2", vendorId: "V-2", amount: 600 }),
    tx({ id: "TX-A3", vendorId: "V-2", amount: 700 }),
    tx({ id: "TX-A4", amount: 800 }),
  ],
  rejectedCount: 1,
});
const uploadB = await persistLedgerUpload(coB.companyId, {
  fileName: "beta.csv",
  contentType: "csv",
  byteSize: 900,
  transactions: [
    tx({ id: "TX-B1", amount: 50 }),
    tx({ id: "TX-B2", amount: 60 }),
    tx({ id: "TX-B3", amount: 70 }),
    tx({ id: "TX-B4", amount: 80 }),
  ],
});

assert(uploadA.validCount === 4 && uploadB.validCount === 4);

/* List isolation */
const listA = await listLedgerUploads(coA.companyId);
const listB = await listLedgerUploads(coB.companyId);
assert(listA.every((u) => u.companyId === coA.companyId));
assert(listB.every((u) => u.companyId === coB.companyId));
assert(!listA.some((u) => u.id === uploadB.id));
assert(!listB.some((u) => u.id === uploadA.id));

/* Cross-tenant get denied */
let cross = false;
try {
  await getLedgerUpload(coA.companyId, uploadB.id, { includeTransactions: true });
} catch (e) {
  cross = e instanceof LedgerAccessError && e.status === 404;
}
assert(cross, "company A cannot read company B upload");

/* Owned get with transactions */
const fullA = await getLedgerUpload(coA.companyId, uploadA.id, { includeTransactions: true });
assert("transactions" in fullA);
assert(fullA.transactions.every((t) => t.id.startsWith("TX-A")));
assert(!fullA.transactions.some((t) => t.id.startsWith("TX-B")));
assert(!fullA.transactions.some((t) => /^TX-10\d\d$/.test(t.id)), "no planted demo txs in store");

/* Analysis from stored upload + link */
const analysis = await runAnalysis("10-K", "admin", {
  graphSource: "ledger",
  transactions: fullA.transactions,
  ledgerUploadId: uploadA.id,
  ledgerCompanyId: coA.companyId,
});
assert(analysis.ledgerUploadId === uploadA.id);
assert(analysis.ledgerCompanyId === coA.companyId);
assert(analysis.transactionSource === "ledger");
assert(analysis.structured.points.every((p) => p.id.startsWith("TX-A")));
await linkAnalysisToUpload(coA.companyId, uploadA.id, analysis.runId);
const linked = await getUploadIdsForRun(analysis.runId);
assert(linked.includes(uploadA.id));

/* Demo mode untouched */
const demo = await runAnalysis("10-K", "admin", { graphSource: "planted" });
assert(demo.ledgerUploadId === undefined);
assert(demo.transactions.length === TRANSACTIONS.length);

/* Soft delete + isolation */
await deleteLedgerUpload(coA.companyId, uploadA.id);
const afterSoft = await listLedgerUploads(coA.companyId);
assert(!afterSoft.some((u) => u.id === uploadA.id));
let softGone = false;
try {
  await getLedgerUpload(coA.companyId, uploadA.id);
} catch (e) {
  softGone = e instanceof LedgerAccessError;
}
assert(softGone, "soft-deleted upload not readable");

/* Hard delete B */
await deleteLedgerUpload(coB.companyId, uploadB.id, { hard: true });
let hardGone = false;
try {
  await getLedgerUpload(coB.companyId, uploadB.id, { includeTransactions: true });
} catch (e) {
  hardGone = e instanceof LedgerAccessError;
}
assert(hardGone);

/* B cannot delete A's (already soft-deleted / wrong owner) */
let delCross = false;
try {
  await deleteLedgerUpload(coB.companyId, uploadA.id, { hard: true });
} catch (e) {
  delCross = e instanceof LedgerAccessError;
}
assert(delCross, "cross-tenant delete denied");

/* --- Security regressions --- */

/* Soft-delete scrubs ciphertext (empty payload after decrypt) */
{
  const co = await createCompany("Scrub Co");
  const up = await persistLedgerUpload(co.companyId, {
    fileName: "scrub.csv",
    contentType: "csv",
    byteSize: 100,
    transactions: [tx({ id: "TX-SCRUB-1", amount: 9999 }), tx({ id: "TX-SCRUB-2", amount: 8888 })],
  });
  await deleteLedgerUpload(co.companyId, up.id); // soft + scrub
  const row = await db.ledgerUpload.findUnique({ where: { id: up.id } });
  assert(row && row.deletedAt, "soft-deleted row retained for metadata");
  const plain = decryptLedgerPayload(co.companyId, {
    ciphertext: Buffer.from(row.ciphertext),
    iv: Buffer.from(row.iv),
    authTag: Buffer.from(row.authTag),
  });
  const parsed = JSON.parse(plain);
  assert(Array.isArray(parsed.transactions) && parsed.transactions.length === 0, "soft-delete must scrub txs");
  assert(row.validCount === 0, "validCount zeroed after scrub");
  results.softDeleteScrub = true;
}

/* Spoofed tiny byteSize cannot bypass payload size enforcement */
{
  const co = await createCompany("Size Co");
  // Build a payload that exceeds LEDGER_MAX_FILE_BYTES when serialized
  const fat = [];
  const pad = "X".repeat(2048);
  let i = 0;
  while (Buffer.byteLength(JSON.stringify({ transactions: fat }), "utf8") < LEDGER_MAX_FILE_BYTES + 1000) {
    fat.push(
      tx({
        id: `TX-FAT-${i}`,
        vendorId: `V-${i}`,
        vendorName: pad,
        amount: i,
      })
    );
    i += 1;
    if (i > 30000) break; // safety
  }
  // Cap rows under LEDGER_MAX_DATA_ROWS if needed by shrinking — size test needs byte overflow
  let denied = false;
  try {
    await persistLedgerUpload(co.companyId, {
      fileName: "fat.json",
      contentType: "json",
      byteSize: 1, // spoof
      transactions: fat.slice(0, Math.min(fat.length, 20000)),
    });
  } catch (e) {
    denied =
      e instanceof LedgerValidationError &&
      (e.status === 413 || String(e.message).includes("maximum"));
  }
  assert(denied, "oversized payload must be refused even if byteSize=1");
  results.byteSizeSpoofDenied = true;
}

/* Crypto: wrong company cannot decrypt; key min length documented */
{
  assert(LEDGER_ENCRYPTION_KEY_MIN_LEN >= 32);
  const blob = encryptLedgerPayload(coA.companyId, JSON.stringify({ transactions: [tx({ id: "TX-CRYPT" })] }));
  const ok = decryptLedgerPayload(coA.companyId, blob);
  assert(JSON.parse(ok).transactions[0].id === "TX-CRYPT");
  let crossCrypt = false;
  try {
    decryptLedgerPayload(coB.companyId, blob);
  } catch {
    crossCrypt = true;
  }
  assert(crossCrypt, "company B key must not decrypt company A ciphertext");
  results.cryptoIsolation = true;
}

/* Bootstrap secret required when configured */
{
  process.env.LEDGER_BOOTSTRAP_SECRET = "bootstrap-secret-value!";
  const badReq = {
    headers: { get: () => null },
  };
  let denied = false;
  try {
    assertLedgerBootstrapAuthorized(badReq);
  } catch (e) {
    denied = e instanceof LedgerAccessError && e.status === 401;
  }
  assert(denied, "missing bootstrap header must 401 when secret set");

  const goodReq = {
    headers: {
      get: (name) => (name === LEDGER_BOOTSTRAP_HEADER ? "bootstrap-secret-value!" : null),
    },
  };
  assertLedgerBootstrapAuthorized(goodReq); // must not throw
  assert(secretsEqual("bootstrap-secret-value!", "bootstrap-secret-value!"));
  assert(!secretsEqual("bootstrap-secret-value!", "bootstrap-secret-value?"));
  delete process.env.LEDGER_BOOTSTRAP_SECRET;
  results.bootstrapAuth = true;
}

/* Production without bootstrap secret → 503 */
{
  const prev = process.env.NODE_ENV;
  process.env.NODE_ENV = "production";
  delete process.env.LEDGER_BOOTSTRAP_SECRET;
  let disabled = false;
  try {
    assertLedgerBootstrapAuthorized({ headers: { get: () => null } });
  } catch (e) {
    disabled = e instanceof LedgerAccessError && e.status === 503;
  }
  process.env.NODE_ENV = prev;
  assert(disabled, "production must refuse open company provisioning");
  results.prodBootstrapRequired = true;
}

/* Company tokens: header extraction only (no body field) */
{
  const req = {
    headers: {
      get: (name) => {
        if (name === "x-company-token") return "fs_header_token";
        if (name === "authorization") return null;
        return null;
      },
    },
  };
  assert(extractCompanyToken(req) === "fs_header_token");
  // Analyze route must not read body.companyToken — verified by source contract + header helper.
  const analyzeSrc = fs.readFileSync(path.join(root, "src/app/api/analyze/route.ts"), "utf8");
  assert(
    !analyzeSrc.includes("body.companyToken"),
    "analyze route must not accept companyToken in JSON body"
  );
  results.headerOnlyToken = true;
}

/* Test reset blocked in production */
{
  const prev = process.env.NODE_ENV;
  process.env.NODE_ENV = "production";
  let blocked = false;
  try {
    await __dangerouslyResetLedgerStoreForTests();
  } catch (e) {
    blocked = e instanceof Error && e.message.includes("production");
  }
  process.env.NODE_ENV = prev;
  assert(blocked);
  results.resetBlockedInProd = true;
}

results.ok = {
  companies: 2,
  isolation: true,
  unauthorized: true,
  softDelete: true,
  hardDelete: true,
  analysisLink: analysis.runId,
  demoIsolated: true,
  softDeleteScrub: results.softDeleteScrub,
  byteSizeSpoofDenied: results.byteSizeSpoofDenied,
  cryptoIsolation: results.cryptoIsolation,
  bootstrapAuth: results.bootstrapAuth,
  prodBootstrapRequired: results.prodBootstrapRequired,
  headerOnlyToken: results.headerOnlyToken,
  resetBlockedInProd: results.resetBlockedInProd,
};

console.log(JSON.stringify({ ok: true, results }, null, 2));
console.log("\nLedger persistence tests passed.");
