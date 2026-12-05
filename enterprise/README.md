# FinSight — Dual-Pipeline Multi-Agent Financial Anomaly Detection (FYP)

**Final Year Project demonstration** — not a production banking platform.

FinSight is a local web app that runs a **rule-based dual pipeline** over structured ledgers and (optionally) unstructured documents, then produces a **0–100 weighted risk score** (70% pipeline / 20% compliance / 10% ratios), agent findings with evidence refs, U.S. regulation citations (SOX / SEC / GAAP / FinCEN), and plain-English explanations.

It supports two **strictly isolated** modes:

| Mode | Data |
| --- | --- |
| **Demo / planted** | Systems Limited (SYS) FY2025 claim register + synthetic disbursement ledger + planted graph enrichment + demo documents |
| **Ledger** | User-uploaded CSV/XLSX transactions only — **never** falls back to planted SYS txs, docs, ratios, claims, graph enrichment, or Demo history |

---

## 1. Quick start

### Requirements
- **Node.js 20+** (or Bun 1.1+)
- Optional internet only for `npm install` and for the **optional** LLM document scan

### Setup

```bash
cd FinSight
npm install
copy .env.example .env   # Windows; or: cp .env.example .env
```

Edit `.env` at minimum:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLite file (default `file:../.data/finsight.db`) or Postgres URL |
| `LEDGER_ENCRYPTION_KEY` | ≥32 chars — AES-256-GCM for persisted ledger uploads |
| `LEDGER_BOOTSTRAP_SECRET` | Required in production to create companies |
| `FINSIGHT_DEMO_ENCRYPTION_KEY` | Optional — Security-tab demo cipher only |

Then apply the Prisma schema (Company, LedgerUpload, AnalysisRun, …):

```bash
npx prisma generate
npx prisma db push
npm run dev
```

Open **http://localhost:3000**. The dashboard auto-runs a **Demo** analysis on first load.

> Port busy? `npx next dev -p 3001`

### Production build

```bash
npm run build          # uses next build --webpack
npm run start
```

---

## 2. What is implemented (honest)

| Feature | Status | Notes |
| --- | --- | --- |
| Dual pipeline (DBSCAN + graph + agents) | **Implemented** | Rule-based agents, not autonomous LLM agents |
| Risk score 70/20/10 | **Implemented** | Unavailable ratio leg is redistributed (not treated as zero risk) |
| Cross-agent validation (≥2 agents) | **Implemented** | Heuristic corroboration |
| Compliance rule checks | **Implemented** | Driven by findings this run |
| Mode-aware ratios / claims | **Implemented** | Ledger never uses SYS statement figures or claims |
| Optional document scan | **Implemented** | LLM if configured, else regex heuristic; **does not affect risk** |
| Smart Audit history | **Implemented** | Prisma `AnalysisRun` — genuine saved runs only |
| Ledger upload + encryption | **Implemented** | Company token + AES-256-GCM at rest |
| RBAC | **Simulated** | UI-selected role string; APIs check the claim, not login |
| Audit hash chain (Security tab) | **In-memory** | Resets on process restart |
| AnalysisRun hash chain | **Database** | Detects casual tampering; not immutable vs DB admin |
| Authentication / NextAuth | **Not configured** | Dependency present; no login flow |
| Downloadable audit “package” | **Demo only** | Checklist + audit event; no archive file |

Demo corpus: **Systems Limited (SYS) FY2025** claims + synthetic ledger + 10 planted forensic documents. Always labelled as Demo when that mode is active.

---

## 3. Guided tour (tabs)

Header: **report type**, **simulated role**, **Demo vs Ledger**, **Run Analysis**.

| Tab | Data source |
| --- | --- |
| Overview | Latest `/api/analyze` result (risk, pipelines, alerts) |
| Claim Verification | Demo: SYS claim register. Ledger: unavailable (no SYS borrow) |
| Unstructured | Graph from this run + optional `/api/llm-context` scan |
| Structured | DBSCAN on this run’s transactions |
| Agents & Validation | Agent findings + cross-validation from this run |
| Compliance | Compliance engine output for this run |
| Ratio Monitor | Demo: SYS + hygiene. Ledger: hygiene only |
| Smart Audit | Report-type plan + Prisma history for **this mode only** |
| Security & Trail | `/api/audit` — demo cipher, simulated RBAC, in-memory chain |

---

## 4. API endpoints

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/analyze` | POST | Full analysis. Body: `reportType`, `role`, `graphSource` (`planted`\|`ledger`), optional `transactions` / `uploadId` / `docs` |
| `/api/analysis-history` | GET | Prisma history for one mode. Query: `graphSource`, `role` |
| `/api/llm-context` | POST | Optional document scan (mode-isolated; not in risk score) |
| `/api/audit` | GET/POST | Security snapshot + in-memory audit chain |
| `/api/ledger/companies` | POST | Create company (bootstrap secret in prod) |
| `/api/ledger/uploads` | GET/POST | List / persist encrypted ledger |
| `/api/ledger/uploads/:id` | GET/DELETE | Fetch / soft-or-hard delete |

Invalid `graphSource` values are **rejected** (400), not silently remapped to Demo.

---

## 5. Project structure

```
FinSight/
├── prisma/schema.prisma          # SQLite/Postgres: Company, LedgerUpload, AnalysisRun, …
├── docs/                         # LEDGER_PERSISTENCE.md, ANALYSIS_HISTORY.md
├── scripts/                      # regression tests (npm run test:*)
├── src/app/page.tsx              # console UI
├── src/app/api/                  # analyze, analysis-history, llm-context, audit, ledger/*
├── src/components/finsight/      # dashboard tabs
└── src/lib/finsight/
    ├── engine/                   # orchestrator, risk, agents, dbscan, graph, …
    ├── data/                     # planted demo corpus
    ├── ledger/                   # CSV/XLSX parse + persistence
    └── types.ts
```

---

## 6. Practical limits

- Upload size: **8 MiB**; rows: **25,000** (refuse entirely — no silent truncate).
- Duplicate-pair hygiene uses pairwise comparison — fine for demo sizes; very large ledgers will slow.
- Analysis runs **synchronously** in the request — not a background job queue.
- Smart Audit history: Prisma DB (survives restart); soft cap ~40 runs per mode.
- Optional LLM needs network + SDK credentials; otherwise heuristic fallback is labelled.

Backup/restore for SQLite history: see `docs/ANALYSIS_HISTORY.md`.

---

## 7. Tests and CI

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and pull request to `main`:

1. `npm ci`
2. Prisma generate + `db push` (ephemeral CI SQLite)
3. `npm run test:ci` (security, history, isolation, risk, agents, ledger, e2e, …)
4. `npm run build` (`next build --webpack`)

Locally:

```bash
npm run test:ci
```

Or run suites individually (`test:security`, `test:smart-audit-history`, `test:database-history`, `test:llm-context`, `test:document-isolation`, `test:risk`, `test:dbscan-agents`, `test:agents`, `test:e2e-demo-ledger`, `test:ratios-mode`, …).

History/persistence tests use **isolated** SQLite files under `.data/` — not your production `finsight.db`.

---

## 8. Troubleshooting

| Problem | Fix |
| --- | --- |
| Port 3000 in use | `npx next dev -p 3001` |
| Prisma / AnalysisRun errors | `npx prisma generate` then `npx prisma db push` (stop `next dev` on Windows if DLL is locked) |
| Ledger encrypt errors | Set `LEDGER_ENCRYPTION_KEY` ≥ 32 characters in `.env` |
| LLM says heuristic / unavailable | Expected without credentials — risk score unchanged |
| Charts empty | Wait for auto Demo run, or press **Run Analysis** |

---

## 9. Tech stack

Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS 4 · shadcn/ui · Recharts ·
Framer Motion · Prisma (SQLite by default) · optional `z-ai-web-dev-sdk` for document scan.

**Do not claim** production-grade authentication, immutable audit storage, calibrated probability fraud scores, or autonomous multi-agent AI unless those capabilities are added and verified separately.
