# Backend Integration

## Endpoints

| Method | Path | Auth |
|---|---|---|
| GET | `/api/causes/health` | open |
| GET | `/api/causes/companies` | role |
| GET | `/api/causes/companies/<ticker>` | role |
| GET | `/api/causes/anomalies` | role (+ filters) |
| GET | `/api/causes/anomalies/<explanation_id>` | role |
| GET | `/api/causes/coverage` | role |

Simulated role via `?role=` or `X-FinSight-Role` (admin|analyst|auditor), implemented in `cause_identification/api/auth.py` (separate from CCAI auth module).

## Data sources (read-only)

- Phase 5 `explanations.json`, contributions/relationships/evidence CSVs  
- Phase 6 `interpretations.json`  
- Phase 2 anomaly records (source refs / classifications)  
- Phase 1 change records (source PDF/page when present)  

No writes into Phase 1–6 directories except Phase 7’s own `data/cause_identification/phase7/` snapshot + Phase 6 freeze manifest.
