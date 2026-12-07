# FinSight — Deployment Guide (FYP)

**Audience:** local Final Year Project demonstration and university evaluation.  
**Not** a public multi-user or internet-facing production guide.

This document describes how to **install, configure, run, test, and build** FinSight as it exists today. Every command below matches scripts and paths in this repository.

**Evaluator quick path:** [`DEMO_GUIDE.md`](DEMO_GUIDE.md) · Milestone 6 validation report: [`docs/research_report/FinSight_Milestone6_Validation_Report.md`](docs/research_report/FinSight_Milestone6_Validation_Report.md). Primary financial-intelligence demo URL after `python app.py`: `http://127.0.0.1:5000/dossier`.

---

## 1. Architecture overview

FinSight is a **dual stack**. The Enterprise Next.js app and the Flask/Python apps are **independent**. Flask is **not** required for Enterprise to run.

| Component | Path | Port | Required for Enterprise demo? | Role |
| --- | --- | --- | --- | --- |
| **Enterprise (Next.js)** | `enterprise/` | **3000** | **Yes** | Fraud / anomaly UI, APIs, Prisma persistence, Smart Audit |
| **Flask Mid-1 / Mid-2** | `app.py` (+ templates/static) | **5000** (`127.0.0.1`) | No | `/` → `/mid2`; Mid-1 UI (`/mid1`); Mid-2 UI (`/mid2`) |
| **Mid-1 Python package** | `finsight_mid1part/` | n/a | No | Evidence / optional LLM / Streamlit extras |
| **Mid-2 pipeline** | `FinSight Final iteration/` | n/a | No | Offline SYS verification pipeline (source of truth for Mid-2 gold) |
| **Prisma SQLite** | URL in `enterprise/.env` | n/a | Yes (for history + ledger persist) | `Company`, `LedgerUpload`, `AnalysisRun`, … |

```
                    ┌─────────────────────────────┐
   Browser ────────►│  Enterprise Next.js :3000   │──► Prisma SQLite (or Postgres URL)
                    │  (fraud engines + APIs)     │
                    └─────────────────────────────┘
                                   ✕ no HTTP dependency on Flask

                    ┌─────────────────────────────┐
   Browser ────────►│  Flask app.py :5000         │──► Mid-1 / Mid-2 Python code on disk
                    │  (Mid-1 / Mid-2 UI)         │
                    └─────────────────────────────┘
```

**Optional services**

- Anthropic LLM (Mid-1 / Mid-2 writer or extract) — only if `ANTHROPIC_API_KEY` is set.
- Live SEC ingest — only if `SEC_USER_AGENT` is set for Mid-1 SEC paths.
- Enterprise optional document scan (`/api/llm-context`) — uses `z-ai-web-dev-sdk` when available; otherwise heuristic fallback. Does **not** change the main risk score.

---

## 2. Required software and versions

Aligned with CI (`.github/workflows/ci.yml`):

| Software | Version | Used by |
| --- | --- | --- |
| **Node.js** | **20** (20+ recommended) | Enterprise |
| **npm** | Bundled with Node 20 | **Official** package manager for Enterprise |
| **Python** | **3.11** (CI); 3.10+ typically fine | Flask / Mid-1 / Mid-2 |
| **pip** | Current with Python | Python deps |

**Package manager policy**

- Use **`npm ci`** with the committed **`enterprise/package-lock.json`**.
- A `enterprise/bun.lock` file may exist in the tree; **Bun is not the documented installation path**. Do not delete `bun.lock` without team approval. Do not mix Bun and npm installs for the same working tree.

---

## 3. Node.js 20 and npm setup

1. Install [Node.js 20 LTS](https://nodejs.org/).
2. Confirm versions:
# FinSight — Deployment & Operations (combined Flask platform)

One Flask application serves every FinSight surface. The former Next.js
"Enterprise" fraud console was ported into this app (`/fraud`) — there is no
Node.js/Next.js component anymore and no Prisma database.

## 1. Install

```bash
python -m venv .venv && source .venv/bin/activate   # optional
pip install -r requirements.txt
python app.py
# → http://127.0.0.1:5000/  (lands on the FinSight cover page)
```

`requirements.txt` core: `flask`, `requests`, `python-dotenv`.
Optional: `cryptography` — enables the real AES-256-GCM demo cipher in the
Security & Trail tab. Without it that tab reports "unavailable" honestly.

## 2. Routes

| Route | Page |
| --- | --- |
| `/` | Cover page — FinSight wordmark + project description |
| `/mid2` | **Phase 2 — Report Verification** (company identity comes from the loaded pipeline outputs) |
| `/fraud` | **Phase 3 — Fraud Detection console** (dual-pipeline, multi-agent) |
| `/mid1` | **Phase 1 — Report Generation** |
| `/ccai` (+ `/ccai/*`) | Analyst module — Cross-Company Intelligence research SPA |
| `/causes` (+ `/causes/*`) | Analyst module — Anomaly Causes research SPA |
| `/api/mid1/*`, `/api/mid2/*` | Report Generation / Verification read APIs + external PDF audit |
| `/api/fraud/*` | analyze · scan-docs · audit (GET/POST) · history |
| `/api/ccai/*`, `/api/causes/*` | Read-only research APIs |

Required backend folders (not part of the UI package — restore from your full
project): `finsight_mid1part/`, `scripts/ccai/`, `scripts/cause_identification/`,
`"FinSight Final iteration"/` (Mid-2 gold outputs).

## 3. Ports & binding

- Default bind: `127.0.0.1:5000`. Overrides: `FINSIGHT_FLASK_HOST`,
  `FINSIGHT_FLASK_PORT`. Keep demos on localhost — this is a local FYP demo,
  not a hardened public deployment.

## 4. Fraud Detection notes

- **Demo corpus** ships with the app (`fraud/data.py`): 44-row FY2025 ledger,
  10 documents, 14-node relationship graph, planted fraud patterns. Engines never
  read planted tags.
- **CSV ledger upload**: parsed client-side; limits 8 MB / 25,000 rows (oversize
  refused, never truncated); analysis is stateless — rows are not persisted
  server-side; demo claims are NOT applied to uploaded ledgers.
- **Risk score**: `0.70 × pipeline + 0.20 × compliance + 0.10 × ratios`; when
  statement ratios are unavailable the 10% leg is redistributed (missing ≠ clean).
- **History**: in-memory (process-local), resets on Flask restart. Not durable.

## 5. Environment variables

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Optional Report Generation LLM writer (`use_llm: true`) |
| `FINSIGHT_MODEL` | Optional Anthropic model override |
| `SEC_USER_AGENT` | Required only for live SEC ingest |
| `FINSIGHT_DEMO_ENCRYPTION_KEY` | Optional Security-tab demo key (min 16 chars) |
| `FINSIGHT_FLASK_HOST` / `FINSIGHT_FLASK_PORT` | Bind overrides |

## 6. Security honesty (read before demoing)

1. **Simulated RBAC** — roles are UI-selected claims; APIs check permissions
   against the claimed string, not an authenticated identity. There is no login.
2. **Audit trail** — SHA-256 hash chain in process memory. Detects local
   tampering of entries/links; resets on restart; not durable.
3. **Demo encryption** — AES-256-GCM over the demo corpus with an env key or a
   process-ephemeral key. Ciphertext shown in the tab is a live round-trip demo,
   not stored document encryption.
4. **Trust scores are not interchangeable** — Mid-2 claim-support rate ≠ fraud
   risk score ≠ legacy pipeline deduction. Each screen labels its own metric.
5. **Scores are not proof** — the fraud score summarises evidence intensity.
   The demo corpus exists so every detector can be shown firing; planted tags
   are narration only and never read by the engines.
