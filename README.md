# FinSight

## Layout

| Path | Role |
| --- | --- |
| `FinSight Final iteration/` | Finalized Mid-2 pipeline (source of truth for SYS financial data & verification) |
| `enterprise/` | FinSight Enterprise (Next.js) — fraud engines, ledger, RBAC, Claim Verification tab |
| `mid2_web.py`, `mid2_actions.py`, `templates/`, `static/` | Flask Mid-2 bridge UI |
| `finsight_mid1part/`, `app.py` | Mid-1 / Flask POC |

## Quick start

### Mid-2 (Python)

```bash
cd "FinSight Final iteration"
pip install -r requirements.txt
python -m pytest tests/ -q
python pipeline_mid2.py --skip-pdf-ingest --max-retries 1
```

### Enterprise (Next.js)

```bash
cd enterprise
npm ci
copy .env.example .env
npm run db:generate
npm run dev
```

### Flask POC + Mid-1 / Mid-2 UI

```bash
pip install -r requirements.txt
python app.py
# open /     — POC Report Trust (template report + controlled ~8% revenue inflation)
# open /mid1 — Mid-1 evidence verification (optional LLM)
# open /mid2 — Mid-2 independent verification is primary; generation is separate
```

POC report generation is **template-based** (not a live LLM). No API keys are required for `/`.

Optional Mid-1 environment variables (loaded from a root `.env` via `python-dotenv` if installed; already-exported shell vars win):

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Optional Mid-1 LLM writer when `use_llm: true` |
| `FINSIGHT_MODEL` | Optional Anthropic model override |
| `SEC_USER_AGENT` | Required only for live SEC ingest (`source=sec`) |

Install Mid-1 extras (Streamlit / optional Anthropic) from `finsight_mid1part/requirements.txt` when needed.

```bash
python -m pytest test_pipeline.py -q
python -m pytest finsight_mid1part/tests/ -q
```

- Working FY2024 statement figures follow **AR2025 restated** comparatives.
- **Original vs restated** FY2024 ratios are exposed (Flask dashboard + Enterprise `SYS_DUAL_BASIS_FY2024`).
- **Independent verification** is the primary trust regime; generation closed-loop is labeled separately.
- Trust scores are **not interchangeable** — see `enterprise/docs/TRUST_SCORES.md` (POC weighted deduction ≠ Mid-2/Enterprise claim support rate ≠ fraud risk).
- Enterprise Claims embeds a **static Mid-2 snapshot** (`sys.ts`); `npm run test:sys-snapshot` fails if Mid-2 `generated_at` drifts.
