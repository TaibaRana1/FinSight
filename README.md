# FinSight

Integrated repository for the FinSight FYP: **Python Mid-2** claim verification, **Flask / Mid-1** UI, and **Enterprise** Next.js fraud-detection console.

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

### Flask Mid-2 UI

```bash
pip install -r requirements.txt
python app.py
# open /mid2 — independent verification is primary; generation is separate
```

## Data honesty

- Working FY2024 statement figures follow **AR2025 restated** comparatives.
- **Original vs restated** FY2024 ratios are exposed (Flask dashboard + Enterprise `SYS_DUAL_BASIS_FY2024`).
- **Independent verification** is the primary trust regime; generation closed-loop is labeled separately.
