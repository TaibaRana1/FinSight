"""Security & trail helpers for the Fraud Detection module.

Honest scope (mirrors the Enterprise security.ts):
- Demo document encryption: AES-256-GCM via the `cryptography` package when
  available (env key or process-ephemeral key). If the package is missing the
  mode is reported as "unavailable" — the UI shows an honest state, never fake
  ciphertext.
- Audit trail: SHA-256 hash chain in process memory. Detects in-memory
  tampering; resets on server restart.
- RBAC: simulated roles claimed by the client, checked against the matrix.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
from datetime import datetime

from . import data as D

DEMO_ENCRYPTION_KEY_ENV = "FINSIGHT_DEMO_ENCRYPTION_KEY"
DEMO_ENCRYPTION_KEY_MIN_LEN = 16

try:  # optional dependency — honest fallback when absent
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
    _HAS_AESGCM = True
except Exception:  # pragma: no cover - environment dependent
    AESGCM = None
    _HAS_AESGCM = False


# --------------------------------------------------------------------------
# Audit hash chain (process memory)
# --------------------------------------------------------------------------

_CHAIN: list[dict] = []


def _hash_event(ev: dict) -> str:
    payload = f"{ev['id']}|{ev['ts']}|{ev['actor']}|{ev['role']}|{ev['action']}|{ev['target']}|{ev.get('meta') or ''}|{ev['prevHash']}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def record_event(inp: dict) -> dict:
    prev_hash = _CHAIN[-1]["hash"] if _CHAIN else "GENESIS"
    ev = {
        "id": f"EVT-{len(_CHAIN) + 1:04d}",
        "ts": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.") + f"{datetime.utcnow().microsecond // 1000:03d}Z",
        "actor": inp.get("actor", "web.session"),
        "role": inp.get("role", "admin"),
        "action": inp.get("action", "EVENT"),
        "target": inp.get("target", ""),
        "meta": inp.get("meta"),
        "prevHash": prev_hash,
    }
    ev["hash"] = _hash_event(ev)
    _CHAIN.append(ev)
    return ev


def get_audit_trail(role=None):
    trail = list(reversed(_CHAIN))
    if role == "analyst":
        return [e for e in trail if e["role"] == "analyst"]
    return trail


def verify_chain():
    prev = "GENESIS"
    for ev in _CHAIN:
        rest = {k: v for k, v in ev.items() if k != "hash"}
        expected = _hash_event(rest)
        if ev["prevHash"] != prev or ev["hash"] != expected:
            return {"valid": False, "headHash": ev["hash"], "length": len(_CHAIN)}
        prev = ev["hash"]
    return {"valid": True, "headHash": _CHAIN[-1]["hash"] if _CHAIN else "GENESIS", "length": len(_CHAIN)}


# --------------------------------------------------------------------------
# Demo encryption (AES-256-GCM when cryptography is available)
# --------------------------------------------------------------------------

_demo_key_state = {"key": None, "mode": None, "fingerprint": None, "reason": None}


def _fingerprint_of(key: bytes) -> str:
    return "sha256:" + hashlib.sha256(key).hexdigest()[:16]


def resolve_demo_encryption_key():
    if not _HAS_AESGCM:
        return False, {
            "mode": "unavailable",
            "fingerprint": None,
            "reason": "The `cryptography` package is not installed in this Python environment, so the AES-256-GCM demo cipher cannot run. Install it (`pip install cryptography`) to enable the encryption demo — no simulated ciphertext is shown.",
        }
    from_env = (os.environ.get(DEMO_ENCRYPTION_KEY_ENV) or "").strip()
    if from_env and len(from_env) < DEMO_ENCRYPTION_KEY_MIN_LEN:
        return False, {
            "mode": "unavailable",
            "fingerprint": None,
            "reason": f"{DEMO_ENCRYPTION_KEY_ENV} is set but too short (min {DEMO_ENCRYPTION_KEY_MIN_LEN} characters). Refusing to encrypt with a weak key.",
        }
    if from_env:
        key = hashlib.sha256(f"finsight-demo-v1:{from_env}".encode("utf-8")).digest()
        state = {"key": key, "mode": "env_configured", "fingerprint": _fingerprint_of(key), "reason": None}
        _demo_key_state.update(state)
        return True, state
    if _demo_key_state.get("mode") != "ephemeral_process":
        key = secrets.token_bytes(32)
        _demo_key_state.update({
            "key": key, "mode": "ephemeral_process", "fingerprint": _fingerprint_of(key),
            "reason": f"{DEMO_ENCRYPTION_KEY_ENV} not set — using a process-ephemeral random key for the Security-tab demo only. Ciphertext is not persisted.",
        })
    return True, _demo_key_state


def get_demo_encryption_status():
    ok, state = resolve_demo_encryption_key()
    if not ok:
        return {"mode": "unavailable", "fingerprint": None, "message": state["reason"]}
    message = (
        f"Demo AES-256-GCM uses {DEMO_ENCRYPTION_KEY_ENV} (server-side only). Ciphertext in this tab is a live demo, not stored document encryption."
        if state["mode"] == "env_configured"
        else state.get("reason") or "Demo AES-256-GCM uses a process-ephemeral key. Not for persisted data."
    )
    return {"mode": state["mode"], "fingerprint": state["fingerprint"], "message": message}


def encrypt_corpus():
    ok, state = resolve_demo_encryption_key()
    if not ok:
        return []
    key = state["key"]
    rotated_at = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.") + f"{datetime.utcnow().microsecond // 1000:03d}Z"
    out = []
    for d in D.DOCS:
        iv = secrets.token_bytes(12)
        aes = AESGCM(key)
        ciphertext = aes.encrypt(iv, d["body"].encode("utf-8"), None)
        out.append({
            "docId": d["id"], "algorithm": "AES-256-GCM",
            "keyFingerprint": state["fingerprint"],
            "ivPreview": (iv.hex()[:24]),
            "ciphertextPreview": (base64.b64encode(ciphertext).decode("ascii")[:44]),
            "encryptedBytes": len(ciphertext), "rotatedAt": rotated_at,
        })
    return out


def encryption_self_test() -> bool:
    ok, state = resolve_demo_encryption_key()
    if not ok:
        return False
    try:
        sample = "FinSight demo payload — wire instruction sample"
        iv = secrets.token_bytes(12)
        aes = AESGCM(state["key"])
        ct = aes.encrypt(iv, sample.encode("utf-8"), None)
        out = aes.decrypt(iv, ct, None).decode("utf-8")
        return out == sample
    except Exception:
        return False


def security_snapshot(role: str):
    parsed = role if role in D.ROLES else "admin"
    chain_status = verify_chain()
    enc = get_demo_encryption_status()
    self_test = encryption_self_test()
    return {
        "rbac": {
            "permissions": D.PERMISSIONS,
            "activeRole": parsed,
            "simulated": True,
            "note": "Roles are selected in the UI for demonstration. Requests send a claimed role string — there is no login or authenticated identity.",
        },
        "encryption": encrypt_corpus(),
        "encryptionMeta": {
            "mode": enc["mode"], "fingerprint": enc["fingerprint"],
            "selfTestPassed": self_test, "message": enc["message"], "persistsDocuments": False,
        },
        "auditChain": {
            "length": chain_status["length"], "headHash": chain_status["headHash"],
            "chainValid": chain_status["valid"],
            "verifiedAt": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.") + f"{datetime.utcnow().microsecond // 1000:03d}Z",
            "storage": "in_memory_process",
            "note": "In-memory SHA-256 hash chain for this Flask process. Resets on server restart. Detects local tampering of entries/links; not durable and not proof against an attacker who can rewrite process memory.",
        },
        "controlsNote": "FYP demonstration controls: (1) AES-256-GCM demo cipher for Security-tab samples — env key or process-ephemeral key, not a claim of production document storage. (2) In-memory SHA-256 audit chain — integrity check within this process only. (3) Simulated RBAC — APIs enforce permissions against the client-claimed role, not authenticated users.",
    }


def parse_role(raw):
    return raw if raw in D.ROLES else None


def require_permission(raw_role, permission_id):
    role = parse_role(raw_role)
    if not role:
        return False, 400, "Invalid or missing role (expected admin|analyst|auditor)."
    if not D.can(role, permission_id):
        return False, 403, f"Simulated role '{role}' is not permitted to perform '{permission_id}'."
    return True, role, None


# --------------------------------------------------------------------------
# Heuristic document scan (deterministic regex cue detector — labelled as such)
# --------------------------------------------------------------------------

_CUE_RULES = [
    {"cueType": "VAGUE_TERM", "severity": "medium", "confidence": 0.72,
     "pattern": re.compile(r"(deliverables TBD|pricing to be finalized|as reasonably requested|as discussed)", re.I),
     "explanation": "The document leans on fuzzy phrases instead of fixed scope or price. Vague paper makes inflated or fake charges hard to challenge later.",
     "regulationRef": "GAAP ASC 450 / SOX §404"},
    {"cueType": "MISSING_PO", "severity": "medium", "confidence": 0.7,
     "pattern": re.compile(r"(no purchase order|without a (purchase )?order|po (number )?(is )?not (referenced|provided|on file))", re.I),
     "explanation": "An invoice with no purchase-order reference cannot be 3-way matched, so nothing proves the goods or services were actually ordered.",
     "regulationRef": "SOX §404 — procurement controls"},
    {"cueType": "ROUND_BILLING", "severity": "medium", "confidence": 0.65,
     "pattern": re.compile(r"(\$(?:9,\d{3}|10,000|24,000|15,000|50,000)\.00 (?:flat fee|due)|flat fee of \$[\d,]+\.00)", re.I),
     "explanation": "A perfectly round fee for undefined work is a common costume for a fictitious charge.",
     "regulationRef": "ACFE fraud tree — billing schemes"},
    {"cueType": "URGENT_REDIRECT", "severity": "critical", "confidence": 0.9,
     "pattern": re.compile(r"(wire instructions have changed|update the vendor master|do not call the old number|process today|confirm receipt of this email)", re.I),
     "explanation": "An outside sender is rushing a bank-detail change and blocking callbacks. That is the signature of business email compromise (payment scam).",
     "regulationRef": "FinCEN 31 CFR 1020.320 / SOX §404"},
    {"cueType": "PURGE_REQUEST", "severity": "critical", "confidence": 0.92,
     "pattern": re.compile(r"(delete the earlier email chain|move .* to your personal archive|clean folder for the 10-?K binder)", re.I),
     "explanation": "Someone is asking for audit-relevant records to be deleted or hidden before the audit. Destroying such records is a federal crime.",
     "regulationRef": "SOX §802 / 18 U.S.C. §1519"},
    {"cueType": "BILL_AND_HOLD", "severity": "critical", "confidence": 0.88,
     "pattern": re.compile(r"(bill-and-hold|booked .* as December revenue|approval form to follow|sign-off .* has not come back)", re.I),
     "explanation": "Revenue was counted before the customer signed off, while the goods stay in the seller's warehouse — classic premature revenue recognition.",
     "regulationRef": "SEC SAB 101 / GAAP ASC 606-10-55"},
    {"cueType": "MISSING_DISCLOSURE_EVIDENCE", "severity": "high", "confidence": 0.78,
     "pattern": re.compile(r"(management representation was verbal|questionnaire is not on file|no directors or officers .* hold interests)", re.I),
     "explanation": "The company asserts 'no hidden vendor relationships' but the supporting questionnaire is missing and the representation was only verbal — the disclosure has no legs.",
     "regulationRef": "GAAP ASC 850 / SEC Reg S-K Item 404"},
    {"cueType": "DUPLICATE_BILLING", "severity": "high", "confidence": 0.85,
     "pattern": re.compile(r"(re-issue[d]? invoice|process both invoices|original invoice .* re-?issued)", re.I),
     "explanation": "A 're-issued' invoice asks to be paid alongside the original — the same bill twice.",
     "regulationRef": "ACFE fraud tree — billing schemes / SOX §404"},
    {"cueType": "THRESHOLD_STRUCTURING", "severity": "high", "confidence": 0.87,
     "pattern": re.compile(r"(each a bit under the \$10,000|below the procurement committee|avoid .{0,30}committee review|split .* separate (supply )?orders)", re.I),
     "explanation": "Instructions to slice one purchase into smaller ones just under an approval limit — deliberately dodging oversight.",
     "regulationRef": "SOX §404 / ACFE fraud tree"},
]


def detect_heuristics(doc):
    cues = []
    body = doc.get("body", "")
    for rule in _CUE_RULES:
        m = rule["pattern"].search(body)
        if m:
            start = max(0, m.start() - 40)
            excerpt = body[start:m.end() + 40].strip()[:180]
            cues.append({
                "id": f"{doc['id']}-{rule['cueType']}", "docId": doc["id"],
                "cueType": rule["cueType"], "excerpt": excerpt,
                "confidence": rule["confidence"], "severity": rule["severity"],
                "explanation": rule["explanation"], "regulationRef": rule["regulationRef"],
                "source": "heuristic",
            })
    urgent = any(c["cueType"] == "URGENT_REDIRECT" for c in cues)
    evasive = any(c["cueType"] in ("VAGUE_TERM", "PURGE_REQUEST", "MISSING_DISCLOSURE_EVIDENCE") for c in cues)
    sentiment = "evasive+urgent" if urgent and evasive else "urgent" if urgent else "evasive" if evasive or cues else "normal"
    return {
        "docId": doc["id"], "cues": cues, "sentimentFlag": sentiment,
        "summary": (f"{len(cues)} rule-based fraud cue(s) found in this {doc['kind']}; strongest: {cues[0]['cueType']}." if cues
                    else f"No fraud cues detected by the rule-based detector ({doc['kind']})."),
        "source": "heuristic", "modelLabel": "Deterministic regex cue detector (not AI-generated)",
    }


def run_heuristic_scan(docs):
    return [detect_heuristics(d) for d in docs]


# --------------------------------------------------------------------------
# Ledger input fingerprint (privacy-safe)
# --------------------------------------------------------------------------

def fingerprint_transactions(txs):
    lines = sorted(f"{t['id']}|{t.get('vendorId', '')}|{t['amount']}|{t.get('date', '')}" for t in txs)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:24]
