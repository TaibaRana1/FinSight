# FinSight

**Local FYP demonstration** — not a public multi-user deployment.  
Full install, ports, env vars, Prisma notes, and security honesty: **[`DEPLOYMENT.md`](DEPLOYMENT.md)**.  
Evaluator walkthrough: **[`DEMO_GUIDE.md`](DEMO_GUIDE.md)** · M6 validation: [`docs/research_report/FinSight_Milestone6_Validation_Report.md`](docs/research_report/FinSight_Milestone6_Validation_Report.md).

## Layout

| Path | Role | Port |
| --- | --- | --- |
| `enterprise/` | FinSight Enterprise (Next.js) — fraud engines, ledger, simulated RBAC, Claim Verification | **3000** |
| `app.py`, `templates/`, `static/`, `mid2_web.py`, `mid2_actions.py` | Flask Mid-1 / Mid-2 / CCAI / Causes / Dossier bridge (`/` → `/mid2`) | **5000** (`127.0.0.1`) |
| `scripts/platform_kernel/` | Intelligence Kernel + unified Financial Intelligence Dossier (Milestone 4) | served via `/dossier`, `/api/dossier` |
| `scripts/evaluation/` | Milestone 5 research evaluation harness | `python scripts/evaluation/run_evaluation.py` |
| `finsight_mid1part/` | Mid-1 Python package (optional LLM / Streamlit extras) | n/a |
| `FinSight Final iteration/` | Mid-2 pipeline (source of truth for SYS financial data & verification) | n/a |

Flask is **optional** and **not** required for Enterprise to run. Keep demos on **localhost**.

## Quick start

### Enterprise (Next.js) — minimum demo

```bash
cd enterprise
npm ci
copy .env.example .env   # then edit enterprise/.env — never commit secrets
npm run db:generate
npx prisma db push
npm run dev              # or: npx next dev -p 3000
# → http://localhost:3000
```

Supported package manager: **npm** + `enterprise/package-lock.json` (Node **20**). Bun is not the documented path.

### Flask Mid-1 / Mid-2 UI (optional)

```bash
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:5000/  — redirects to Final Iteration (/mid2)
#   /mid1 — FYP-1 Mid Evaluation (optional LLM)
#   /mid2 — Final Iteration (Systems Limited)
#   /dossier — Unified Financial Intelligence Dossier (Trust + Causes + CCAI; Milestone 4)
#   /api/dossier/SYS — Trust-only consolidated dossier JSON
#   /api/dossier/KOHC — Causes + CCAI synthesised dossier JSON (Tier A example)
#   /api/dossier/KOHC/reports/consolidated — consolidated report projection
```

Kernel: [`FINSIGHT_INTELLIGENCE_KERNEL.md`](FINSIGHT_INTELLIGENCE_KERNEL.md) · Causes: [`FINSIGHT_CAUSES_INTEGRATION.md`](FINSIGHT_CAUSES_INTEGRATION.md) · CCAI: [`FINSIGHT_CCAI_INTEGRATION.md`](FINSIGHT_CCAI_INTEGRATION.md).

No API keys are required for Mid-1 template mode or Mid-2 bundle viewing.

Optional Mid-1 environment variables (root `.env` via `python-dotenv` if installed; already-exported shell vars win):

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Optional Mid-1 LLM writer when `use_llm: true` |
| `FINSIGHT_MODEL` | Optional Anthropic model override |
| `SEC_USER_AGENT` | Required only for live SEC ingest (`source=sec`) |

Install Mid-1 extras from `finsight_mid1part/requirements.txt` when needed. Keep Python requirement files **separate**.

```bash
python -m pytest test_pipeline.py -q
python -m pytest finsight_mid1part/tests/ -q
```

**Legacy root POC** (`report_generator.py`, `finance_engine.py`, `trust_score.py`, …) is **test-only**. It deliberately inflates revenue (~8%) to exercise verification and is **not** served by Flask Mid-1/Mid-2. Do not demo it as a live financial report.

### Mid-2 (Python)

```bash
cd "FinSight Final iteration"
pip install -r requirements.txt
python -m pytest tests/ -q
python pipeline_mid2.py --skip-pdf-ingest --max-retries 1
```

- Working FY2024 statement figures follow **AR2025 restated** comparatives.
- **Original vs restated** FY2024 ratios are exposed (Flask dashboard + Enterprise `SYS_DUAL_BASIS_FY2024`).
- **Independent verification** is the primary trust regime; generation closed-loop is labeled separately.
- Trust scores are **not interchangeable** — see `enterprise/docs/TRUST_SCORES.md` (legacy root pipeline weighted deduction ≠ Mid-2/Enterprise claim support rate ≠ fraud risk).
- Enterprise Claims embeds a **static Mid-2 snapshot** (`sys.ts`); `npm run test:sys-snapshot` fails if Mid-2 `generated_at` drifts.
- Simulated UI roles are **not** real login security — see `DEPLOYMENT.md` §12.
