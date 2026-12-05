/**
 * FinSight security helpers (FYP demonstration).
 *
 * Honest scope:
 * - Demo document encryption: AES-256-GCM with an env key OR a process-ephemeral key.
 *   Ciphertext shown in the Security tab is not persisted — it is a round-trip demo.
 * - Ledger at-rest encryption: see ledger/persistence/crypto.ts (LEDGER_ENCRYPTION_KEY).
 * - Audit trail: SHA-256 hash chain in process memory (globalThis). Survives HMR in
 *   the same Node process; resets on server restart. Detects in-memory tampering of
 *   entries/hashes; does NOT protect against an attacker who can rewrite memory/disk.
 * - RBAC: simulated roles claimed by the client. APIs enforce can(role, …) against the
 *   claimed role string — this is not authenticated identity.
 */

import { createCipheriv, createHash, randomBytes, createDecipheriv } from "node:crypto";
import { DOCS } from "../data/docs";
import { can, PERMISSIONS } from "./rbac";
import type { AuditEvent, EncryptionRecord, Role, SecurityResult } from "../types";

export { PERMISSIONS, permissionsFor, can } from "./rbac";

export const DEMO_ENCRYPTION_KEY_ENV = "FINSIGHT_DEMO_ENCRYPTION_KEY";
export const DEMO_ENCRYPTION_KEY_MIN_LEN = 16;

export type DemoEncryptionMode = "env_configured" | "ephemeral_process" | "unavailable";

type DemoKeyState = {
  key: Buffer;
  mode: Exclude<DemoEncryptionMode, "unavailable">;
  fingerprint: string;
  reason?: string;
};

const gCrypto = globalThis as unknown as {
  __finsightDemoKeyState?: DemoKeyState;
  __finsightAuditChain?: AuditEvent[];
};

function fingerprintOf(key: Buffer): string {
  return `sha256:${createHash("sha256").update(key).digest("hex").slice(0, 16)}`;
}

/**
 * Resolve demo encryption key material.
 * - Env key (FINSIGHT_DEMO_ENCRYPTION_KEY) when long enough.
 * - Else process-ephemeral random key (honest demo; not for persisted secrets).
 * Never uses a hardcoded string secret.
 */
export function resolveDemoEncryptionKey():
  | { ok: true; state: DemoKeyState }
  | { ok: false; mode: "unavailable"; reason: string } {
  const fromEnv = process.env[DEMO_ENCRYPTION_KEY_ENV]?.trim() ?? "";
  if (fromEnv.length > 0 && fromEnv.length < DEMO_ENCRYPTION_KEY_MIN_LEN) {
    return {
      ok: false,
      mode: "unavailable",
      reason: `${DEMO_ENCRYPTION_KEY_ENV} is set but too short (min ${DEMO_ENCRYPTION_KEY_MIN_LEN} characters). Refusing to encrypt with a weak key.`,
    };
  }
  if (fromEnv.length >= DEMO_ENCRYPTION_KEY_MIN_LEN) {
    const key = createHash("sha256").update(`finsight-demo-v1:${fromEnv}`).digest();
    const state: DemoKeyState = {
      key,
      mode: "env_configured",
      fingerprint: fingerprintOf(key),
    };
    gCrypto.__finsightDemoKeyState = state;
    return { ok: true, state };
  }

  if (!gCrypto.__finsightDemoKeyState || gCrypto.__finsightDemoKeyState.mode !== "ephemeral_process") {
    const key = randomBytes(32);
    gCrypto.__finsightDemoKeyState = {
      key,
      mode: "ephemeral_process",
      fingerprint: fingerprintOf(key),
      reason:
        `${DEMO_ENCRYPTION_KEY_ENV} not set — using a process-ephemeral random key for the Security-tab demo only. Ciphertext is not persisted.`,
    };
  }
  return { ok: true, state: gCrypto.__finsightDemoKeyState };
}

export function getDemoEncryptionStatus(): {
  mode: DemoEncryptionMode;
  fingerprint: string | null;
  message: string;
} {
  const resolved = resolveDemoEncryptionKey();
  if (!resolved.ok) {
    return { mode: "unavailable", fingerprint: null, message: resolved.reason };
  }
  const msg =
    resolved.state.mode === "env_configured"
      ? `Demo AES-256-GCM uses ${DEMO_ENCRYPTION_KEY_ENV} (server-side only). Ciphertext in this tab is a live demo, not stored document encryption.`
      : resolved.state.reason ??
        "Demo AES-256-GCM uses a process-ephemeral key. Not for persisted data.";
  return {
    mode: resolved.state.mode,
    fingerprint: resolved.state.fingerprint,
    message: msg,
  };
}

function encryptDoc(
  key: Buffer,
  plain: string,
  iv: Buffer
): { ciphertext: Buffer; tag: Buffer } {
  const cipher = createCipheriv("aes-256-gcm", key, iv);
  const ct = Buffer.concat([cipher.update(plain, "utf8"), cipher.final()]);
  return { ciphertext: ct, tag: cipher.getAuthTag() };
}

function decryptDoc(key: Buffer, ciphertext: Buffer, iv: Buffer, tag: Buffer): string {
  const decipher = createDecipheriv("aes-256-gcm", key, iv);
  decipher.setAuthTag(tag);
  return Buffer.concat([decipher.update(ciphertext), decipher.final()]).toString("utf8");
}

/** Encrypt the planted demo corpus for the Security-tab demonstration table. */
export function encryptCorpus(): EncryptionRecord[] {
  const resolved = resolveDemoEncryptionKey();
  if (!resolved.ok) return [];
  const { key, fingerprint } = resolved.state;
  const rotatedAt = new Date().toISOString();
  return DOCS.map((d) => {
    const iv = randomBytes(12);
    const { ciphertext } = encryptDoc(key, d.body, iv);
    return {
      docId: d.id,
      algorithm: "AES-256-GCM" as const,
      keyFingerprint: fingerprint,
      ivPreview: iv.toString("base64").slice(0, 16),
      ciphertextPreview: ciphertext.toString("base64").slice(0, 44),
      encryptedBytes: ciphertext.length,
      rotatedAt,
    };
  });
}

/**
 * Round-trip self-test for the demo cipher.
 * Returns false when key is unavailable or decrypt fails.
 */
export function encryptionSelfTest(): boolean {
  const resolved = resolveDemoEncryptionKey();
  if (!resolved.ok) return false;
  try {
    const sample = "FinSight demo payload — wire instruction sample";
    const iv = randomBytes(12);
    const { ciphertext, tag } = encryptDoc(resolved.state.key, sample, iv);
    const out = decryptDoc(resolved.state.key, ciphertext, iv, tag);
    return out === sample;
  } catch {
    return false;
  }
}

/** Test/helper: encrypt+decrypt arbitrary UTF-8 with the resolved demo key. */
export function demoEncryptDecryptRoundTrip(plain: string): {
  ok: boolean;
  mode: DemoEncryptionMode;
  error?: string;
} {
  const resolved = resolveDemoEncryptionKey();
  if (!resolved.ok) return { ok: false, mode: "unavailable", error: resolved.reason };
  try {
    const iv = randomBytes(12);
    const { ciphertext, tag } = encryptDoc(resolved.state.key, plain, iv);
    const out = decryptDoc(resolved.state.key, ciphertext, iv, tag);
    return { ok: out === plain, mode: resolved.state.mode };
  } catch (e) {
    return {
      ok: false,
      mode: resolved.state.mode,
      error: e instanceof Error ? e.message : "encrypt/decrypt failed",
    };
  }
}

/**
 * Prove AEAD integrity: ciphertext sealed with the demo key must not decrypt under a wrong key.
 * Returns true when wrong-key decrypt fails as expected.
 */
export function demoWrongKeyCannotDecrypt(plain: string): boolean {
  const resolved = resolveDemoEncryptionKey();
  if (!resolved.ok) return true;
  const iv = randomBytes(12);
  const { ciphertext, tag } = encryptDoc(resolved.state.key, plain, iv);
  const wrongKey = createHash("sha256").update("finsight-wrong-key-probe").digest();
  try {
    decryptDoc(wrongKey, ciphertext, iv, tag);
    return false;
  } catch {
    return true;
  }
}

/* ------------------------------ Audit trail ---------------------------------- */

const chain: AuditEvent[] = (gCrypto.__finsightAuditChain ??= []);

function hashEvent(ev: Omit<AuditEvent, "hash">): string {
  return createHash("sha256")
    .update(
      `${ev.id}|${ev.ts}|${ev.actor}|${ev.role}|${ev.action}|${ev.target}|${ev.meta ?? ""}|${ev.prevHash}`
    )
    .digest("hex");
}

export function recordEvent(input: {
  actor: string;
  role: Role;
  action: string;
  target: string;
  meta?: string;
}): AuditEvent {
  const prevHash = chain.length ? chain[chain.length - 1].hash : "GENESIS";
  const ev: Omit<AuditEvent, "hash"> = {
    id: `EVT-${String(chain.length + 1).padStart(4, "0")}`,
    ts: new Date().toISOString(),
    actor: input.actor,
    role: input.role,
    action: input.action,
    target: input.target,
    meta: input.meta,
    prevHash,
  };
  const withHash: AuditEvent = { ...ev, hash: hashEvent(ev) };
  chain.push(withHash);
  return withHash;
}

/** Newest-first copy of the in-memory chain. */
export function getAuditTrail(): AuditEvent[] {
  return [...chain].reverse();
}

/** Analysts only see their own simulated-role events when filtering is requested. */
export function getAuditTrailForRole(role: Role): AuditEvent[] {
  const all = getAuditTrail();
  if (role === "admin" || role === "auditor") return all;
  if (role === "analyst") return all.filter((e) => e.role === "analyst");
  return [];
}

export function verifyChain(): { valid: boolean; headHash: string; length: number } {
  let prev = "GENESIS";
  for (const ev of chain) {
    const { hash: _ignored, ...rest } = ev;
    const expect = hashEvent(rest);
    if (ev.prevHash !== prev || ev.hash !== expect) {
      return { valid: false, headHash: ev.hash, length: chain.length };
    }
    prev = ev.hash;
  }
  return {
    valid: true,
    headHash: chain.length ? chain[chain.length - 1].hash : "GENESIS",
    length: chain.length,
  };
}

/** Test-only: clear in-memory chain (simulates process restart). */
export function resetAuditChainForTests(): void {
  chain.length = 0;
  gCrypto.__finsightAuditChain = chain;
}

/** Test-only: mutate an event field without updating hash (breaks integrity). */
export function tamperAuditEventForTests(index: number, patch: Partial<AuditEvent>): void {
  if (index < 0 || index >= chain.length) throw new Error("audit index out of range");
  chain[index] = { ...chain[index], ...patch };
}

/** Test-only: swap two chain positions (breaks prevHash linkage / order). */
export function reorderAuditChainForTests(i: number, j: number): void {
  if (i < 0 || j < 0 || i >= chain.length || j >= chain.length) {
    throw new Error("audit reorder index out of range");
  }
  const tmp = chain[i];
  chain[i] = chain[j];
  chain[j] = tmp;
}

/** Test-only: reset ephemeral demo key cache. */
export function resetDemoEncryptionStateForTests(): void {
  delete gCrypto.__finsightDemoKeyState;
}

export function securitySnapshot(role: Role): SecurityResult {
  const parsed = parseRole(role) ?? "admin";
  const chainStatus = verifyChain();
  const enc = getDemoEncryptionStatus();
  const selfTest = encryptionSelfTest();
  return {
    rbac: {
      permissions: PERMISSIONS,
      activeRole: parsed,
      simulated: true,
      note: "Roles are selected in the UI for demonstration. Requests send a claimed role string — there is no login or authenticated identity.",
    },
    encryption: encryptCorpus(),
    encryptionMeta: {
      mode: enc.mode,
      fingerprint: enc.fingerprint,
      selfTestPassed: selfTest,
      message: enc.message,
      persistsDocuments: false,
    },
    auditChain: {
      length: chainStatus.length,
      headHash: chainStatus.headHash,
      chainValid: chainStatus.valid,
      verifiedAt: new Date().toISOString(),
      storage: "in_memory_process",
      note: "In-memory SHA-256 hash chain for this Node process. Resets on server restart. Detects local tampering of entries/links; not durable and not proof against an attacker who can rewrite process memory.",
    },
    controlsNote:
      "FYP demonstration controls: (1) AES-256-GCM demo cipher for Security-tab samples — env key or process-ephemeral key, not a claim of production document storage. Persisted ledger uploads use LEDGER_ENCRYPTION_KEY separately. (2) In-memory SHA-256 audit chain — integrity check within this process only. (3) Simulated RBAC — APIs enforce permissions against the client-claimed role, not authenticated users.",
  };
}

export function parseRole(raw: unknown): Role | null {
  if (raw === "admin" || raw === "analyst" || raw === "auditor") return raw;
  return null;
}

/** Shared server helper: require a claimed role to hold a permission. */
export function requirePermission(
  rawRole: unknown,
  permissionId: string
): { ok: true; role: Role } | { ok: false; status: 403 | 400; error: string } {
  const role = parseRole(rawRole);
  if (!role) {
    return { ok: false, status: 400, error: "Invalid or missing role (expected admin|analyst|auditor)." };
  }
  if (!can(role, permissionId)) {
    return {
      ok: false,
      status: 403,
      error: `Simulated role '${role}' is not permitted to perform '${permissionId}'.`,
    };
  }
  return { ok: true, role };
}
