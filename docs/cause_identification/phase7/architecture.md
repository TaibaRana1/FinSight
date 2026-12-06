# UI Architecture

Flask SPA parallel to Mid/CCAI shells, **not** inside CCAI.

| Piece | Path |
|---|---|
| Page routes | `app.py` → `/causes`, `/causes/<path>` |
| Template | `templates/causes/app.html` |
| CSS / JS | `static/causes/causes.css`, `causes-api.js`, `causes-app.js` |
| API blueprint | `scripts/cause_identification/api/` → `/api/causes` |
| Data service | `scripts/cause_identification/phase7/presentation_data_service.py` |

## Views

- Company overview (`/causes`)
- Company period summary (`/causes/company/<ticker>`)
- Anomaly explorer with filters (`/causes/explorer`)
- Anomaly detail panels (`/causes/anomaly/<explanation_id>`)
- Coverage / Limitations

Navigation link added on Mid-1 and Mid-2 only. CCAI templates/APIs were not modified.
