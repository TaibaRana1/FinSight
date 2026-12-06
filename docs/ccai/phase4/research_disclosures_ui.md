# CCAI Phase 4 — Research Disclosures UI

## Surfaces

1. **Global banner** on every CCAI page (`templates/ccai/app.html`):  
   “Financial anomalies are research signals that may require further investigation. They are not proof of fraud or financial misconduct.”

2. **Sidebar lane note** — CCAI does not use transaction fraud scores or Report Trust verdicts.

3. **`/ccai/limitations`** — dedicated disclosures page covering Phase 1/2 limitation themes:
   - No labelled fraud ground truth / no precision-recall claims  
   - Small peer groups  
   - Reporting-basis comparability risks  
   - R5 CapEx proxy limitations  
   - Severity ≠ fraud probability  
   - Evidence ≠ visual PDF audit  
   - Phase 17 experimental overlays  

4. **API limitation keys** — when present on `/api/ccai/coverage`, listed under the static disclosures.

5. **Finding / company / evidence detail** — local disclaimer text from API payloads.

## Authentication disclosure

The shell labels the role selector as **Simulated role / Demo RBAC claim — not a verified login**, matching Phase 3 `X-FinSight-Role` behaviour. Operators must not treat this as production auth.
