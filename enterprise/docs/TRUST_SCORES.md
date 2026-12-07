# FinSight trust scores — what each number means

These scores are **not interchangeable**. UIs should name the regime, not present them as one global “trust”.

## 1. Legacy root Trust pipeline (`trust_score.py` · offline / `test_pipeline.py`)

- **Status:** No longer served as a Flask page (`/` redirects to `/mid2`). Modules remain for CI/offline tests.
- **Name:** Report reliability (weighted deduction)
- **Formula:** start at 100; deduct for MISMATCH (12), unverifiable numeric (4), evaluative (3), temporal high (10), temporal medium (5); clamp 0–100
- **Inputs:** claim verification statuses + temporal flags on a **template** report that includes deliberate ~8% revenue inflation
- **Not:** Mid-2 independent claim support rate; not enterprise fraud risk

## 2. Mid-2 Flask (`/mid2` · `mid2_web.py`) & Enterprise Claims tab

- **Name:** Independent claim support rate (report trust)
- **Formula:** `round(100 × supported / total_claims)` from the **independent** verification summary (generation closed-loop is shown separately)
- **Inputs:** Mid-2 numeric claim register vs independent reference (Enterprise embeds a static snapshot in `sys.ts`)
- **Not:** POC deduction score; not ledger anomaly risk

## 3. Mid-1 (`/mid1`)

- **Name:** Claim support rate (and optional “TrustworthySupported” stricter count)
- **Formula:** supported / all claims × 100
- **Inputs:** Mid-1 evidence store for the selected ticker/source

## 4. Enterprise Fraud & Anomaly risk

- **Name:** Risk score (70/20/10)
- **Formula:** weighted agents / compliance / residual noise — see `engine/risk.ts`
- **Unavailable legs:** If compliance has no applicable checks, or ratios are `scope: "unavailable"`, that leg’s weight is **renormalized onto the remaining legs**. Missing checks/statements do **not** count as zero risk.
- **Not a trust score.** High risk ≠ low Mid-2 claim trust. Not a calibrated fraud probability.

## Ledger mode

Enterprise claim trust is **unavailable** for uploaded ledgers (no statement claim register). Do not borrow Systems Limited demo trust.
