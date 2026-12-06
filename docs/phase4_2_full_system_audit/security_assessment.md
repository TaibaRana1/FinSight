# 7. Security Assessment

## HIGH

| Issue | Evidence |
|---|---|
| Simulated RBAC (CCAI + Enterprise UI role) | `scripts/ccai/api/auth.py`; `enterprise/.../rbac.ts`, `security.ts` — client-claimed role |
| Flask + Next typically bound for local demo | Development servers; not production hardened |

## MEDIUM

| Issue | Evidence |
|---|---|
| Ledger Bearer tokens | Real hashing in Prisma `Company.tokenHash`, but bootstrap secrets must be operator-managed (`LEDGER_BOOTSTRAP_SECRET`) |
| Demo encryption / audit trail | Largely in-memory / demo cipher (`/api/audit`) — not a full SIEM |
| Mid has no auth | Anyone on localhost can call Mid APIs |
| Research PDF paths | Allowlisted relative refs only in CCAI — good; no streaming yet |

## LOW / positive controls

| Control | Evidence |
|---|---|
| CCAI GET-only | Blueprint registration |
| Frozen write guard | `readonly_guard.py` + hash tests |
| No CCAI secrets in `NEXT_PUBLIC_*` | Origin URL only |
| Ledger ciphertext at rest | `LedgerUpload` encrypted fields |
| Analysis history hash chain | `AnalysisRun.recordHash` / `prevHash` |

## Classification for FYP

Security posture is **demonstration-appropriate**, **not production-appropriate**. Disclose simulated auth in thesis/viva.
