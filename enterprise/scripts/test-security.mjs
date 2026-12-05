/**
 * Fix 6 — Security & audit integrity (honest FYP controls).
 * Run: npm run test:security
 */
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.chdir(root);

const {
  resolveDemoEncryptionKey,
  getDemoEncryptionStatus,
  encryptionSelfTest,
  demoEncryptDecryptRoundTrip,
  demoWrongKeyCannotDecrypt,
  encryptCorpus,
  recordEvent,
  getAuditTrail,
  getAuditTrailForRole,
  verifyChain,
  resetAuditChainForTests,
  tamperAuditEventForTests,
  reorderAuditChainForTests,
  resetDemoEncryptionStateForTests,
  requirePermission,
  parseRole,
  securitySnapshot,
  can,
  PERMISSIONS,
} = await import("../src/lib/finsight/engine/security.ts");

const { can: rbacCan, isRole } = await import("../src/lib/finsight/engine/rbac.ts");
const { NextRequest } = await import("next/server");
const { POST: analyzePost } = await import("../src/app/api/analyze/route.ts");
const { GET: auditGet, POST: auditPost } = await import("../src/app/api/audit/route.ts");

function assert(cond, msg) {
  if (!cond) throw new Error(`FAIL: ${msg}`);
}

function jsonReq(url, body) {
  return new NextRequest(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function getReq(url) {
  return new NextRequest(url, { method: "GET" });
}

const results = {};
const prevDemoKey = process.env.FINSIGHT_DEMO_ENCRYPTION_KEY;

/* ---- encryption: missing / short / valid / ephemeral / wrong key ---- */
{
  resetDemoEncryptionStateForTests();
  delete process.env.FINSIGHT_DEMO_ENCRYPTION_KEY;
  const ephemeral = resolveDemoEncryptionKey();
  assert(ephemeral.ok === true, "missing env → ephemeral ok");
  assert(ephemeral.state.mode === "ephemeral_process", "ephemeral mode");
  assert(encryptionSelfTest() === true, "ephemeral self-test");
  const rt = demoEncryptDecryptRoundTrip("hello-finsight");
  assert(rt.ok === true && rt.mode === "ephemeral_process", "ephemeral round-trip");
  assert(demoWrongKeyCannotDecrypt("secret-payload") === true, "wrong key cannot decrypt");
  results.ephemeral = { mode: ephemeral.state.mode, selfTest: true, wrongKeyBlocked: true };

  resetDemoEncryptionStateForTests();
  process.env.FINSIGHT_DEMO_ENCRYPTION_KEY = "short";
  const bad = resolveDemoEncryptionKey();
  assert(bad.ok === false && bad.mode === "unavailable", "short key refused");
  assert(encryptionSelfTest() === false, "short key self-test false");
  assert(encryptCorpus().length === 0, "no corpus when unavailable");
  results.shortKey = { refused: true };

  resetDemoEncryptionStateForTests();
  process.env.FINSIGHT_DEMO_ENCRYPTION_KEY = "demo-secret-at-least-16";
  const envOk = resolveDemoEncryptionKey();
  assert(envOk.ok && envOk.state.mode === "env_configured", "env key accepted");
  assert(encryptionSelfTest() === true, "env self-test");
  assert(encryptCorpus().length > 0, "corpus encrypted");
  assert(demoWrongKeyCannotDecrypt("env-sealed") === true, "env wrong key blocked");
  const status = getDemoEncryptionStatus();
  assert(status.mode === "env_configured", "status mode");
  assert(status.message.toLowerCase().includes("demo"), "status honest");
  results.envKey = { mode: status.mode };
}

resetDemoEncryptionStateForTests();
if (prevDemoKey === undefined) delete process.env.FINSIGHT_DEMO_ENCRYPTION_KEY;
else process.env.FINSIGHT_DEMO_ENCRYPTION_KEY = prevDemoKey;

/* ---- audit chain: integrity, tamper, prevHash, reorder, restart ---- */
{
  resetAuditChainForTests();
  assert(verifyChain().valid === true && verifyChain().length === 0, "empty chain valid");

  recordEvent({ actor: "t1", role: "admin", action: "ANALYSIS_RUN", target: "demo" });
  recordEvent({ actor: "t2", role: "analyst", action: "ROLE_SWITCH", target: "analyst" });
  recordEvent({ actor: "t3", role: "auditor", action: "VIEW", target: "trail" });
  assert(verifyChain().valid === true && verifyChain().length === 3, "valid chain");

  const analystView = getAuditTrailForRole("analyst");
  assert(analystView.every((e) => e.role === "analyst"), "analyst filter");
  assert(getAuditTrailForRole("admin").length === 3, "admin sees all");

  tamperAuditEventForTests(1, { action: "TAMPERED" });
  assert(verifyChain().valid === false, "modified entry fails");
  results.tamperEntry = true;

  resetAuditChainForTests();
  recordEvent({ actor: "a", role: "admin", action: "A1", target: "x" });
  recordEvent({ actor: "b", role: "admin", action: "A2", target: "y" });
  tamperAuditEventForTests(1, { prevHash: "DEADBEEF" });
  assert(verifyChain().valid === false, "broken prevHash fails");
  results.brokenPrevHash = true;

  resetAuditChainForTests();
  recordEvent({ actor: "a", role: "admin", action: "A1", target: "x" });
  recordEvent({ actor: "b", role: "admin", action: "A2", target: "y" });
  recordEvent({ actor: "c", role: "admin", action: "A3", target: "z" });
  reorderAuditChainForTests(0, 2);
  assert(verifyChain().valid === false, "reordered entries fail");
  results.reorder = true;

  resetAuditChainForTests();
  assert(verifyChain().length === 0 && getAuditTrail().length === 0, "restart/reset clears chain");
  results.restart = { cleared: true };
}

/* ---- RBAC matrix + browser-safe module ---- */
{
  assert(parseRole("admin") === "admin", "parse admin");
  assert(parseRole("hacker") === null, "reject invalid role");
  assert(parseRole(undefined) === null, "missing role null");
  assert(isRole("auditor") && !isRole("root"), "isRole");

  assert(requirePermission("auditor", "run_analysis").ok === false, "auditor denied analyze");
  assert(requirePermission("nope", "run_analysis").status === 400, "invalid role 400");
  assert(requirePermission(undefined, "run_analysis").status === 400, "missing role 400");
  assert(requirePermission("analyst", "run_analysis").ok === true, "analyst allowed");
  assert(can("analyst", "view_audit_trail") === false, "analyst no trail");
  assert(rbacCan("auditor", "run_analysis") === false, "rbac auditor");

  const rbacSrc = fs.readFileSync(path.join(root, "src/lib/finsight/engine/rbac.ts"), "utf8");
  assert(!rbacSrc.includes("node:crypto"), "rbac must not import node:crypto");
  assert(!rbacSrc.includes('from "crypto"') && !rbacSrc.includes("from 'crypto'"), "rbac no crypto");
  assert(PERMISSIONS.length >= 5, "permissions list");
  results.rbac = { matrix: true, browserSafe: true };
}

/* ---- API: client-claimed role cannot bypass server checks ---- */
{
  const denied = await analyzePost(
    jsonReq("http://localhost/api/analyze", { reportType: "10-K", role: "auditor", graphSource: "planted" })
  );
  assert(denied.status === 403, `auditor analyze must 403, got ${denied.status}`);
  const deniedBody = await denied.json();
  assert(deniedBody.ok === false, "auditor analyze body ok=false");

  const allowed = await analyzePost(
    jsonReq("http://localhost/api/analyze", { reportType: "10-K", role: "admin", graphSource: "planted" })
  );
  assert(allowed.status === 200, `admin analyze 200, got ${allowed.status}`);
  const allowedBody = await allowed.json();
  assert(allowedBody.ok === true && allowedBody.result?.risk, "admin analyze succeeds");

  const badRole = await analyzePost(
    jsonReq("http://localhost/api/analyze", { reportType: "10-K", role: "root", graphSource: "planted" })
  );
  assert(badRole.status === 400, `invalid role analyze 400, got ${badRole.status}`);

  const missingRole = await analyzePost(
    jsonReq("http://localhost/api/analyze", { reportType: "10-K", graphSource: "planted" })
  );
  assert(missingRole.status === 400, `missing role analyze 400, got ${missingRole.status}`);

  const auditDenied = await auditGet(getReq("http://localhost/api/audit?role=analyst"));
  const auditDeniedJson = await auditDenied.json();
  assert(auditDeniedJson.auditTrailDenied === true, "analyst trail denied flag");
  assert(Array.isArray(auditDeniedJson.auditTrail) && auditDeniedJson.auditTrail.length === 0, "analyst empty trail");

  const auditWriteDenied = await auditPost(
    jsonReq("http://localhost/api/audit", { role: "analyst", action: "MANUAL_NOTE", target: "x" })
  );
  assert(auditWriteDenied.status === 403, "analyst cannot write non-session audit");

  const roleSwitch = await auditPost(
    jsonReq("http://localhost/api/audit", {
      role: "analyst",
      action: "ROLE_SWITCH",
      target: "analyst",
      actor: "web.session",
    })
  );
  assert(roleSwitch.status === 200, "ROLE_SWITCH session event allowed");

  results.api = {
    auditorBlocked: true,
    adminAllowed: true,
    invalidRoleBlocked: true,
    analystTrailDenied: true,
  };
}

/* ---- snapshot honesty ---- */
{
  resetAuditChainForTests();
  recordEvent({ actor: "sys", role: "admin", action: "BOOT", target: "test" });
  const snap = securitySnapshot("admin");
  assert(snap.rbac.simulated === true, "simulated flag");
  assert(snap.auditChain.storage === "in_memory_process", "storage label");
  assert(snap.encryptionMeta.persistsDocuments === false, "demo does not persist");
  assert(
    snap.controlsNote.toLowerCase().includes("demonstration") ||
      snap.controlsNote.toLowerCase().includes("fyp"),
    "controls note"
  );
  assert(!snap.controlsNote.toLowerCase().includes("production-grade"), "no production-grade claim");
  assert(!snap.controlsNote.toLowerCase().includes("tamper-proof"), "no tamper-proof claim");
  results.snapshot = {
    mode: snap.encryptionMeta.mode,
    storage: snap.auditChain.storage,
  };
}

console.log("OK test-security", JSON.stringify(results, null, 2));
