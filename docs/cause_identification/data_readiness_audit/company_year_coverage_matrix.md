# 4. Company–Year Coverage Matrix

**Sources:** `_audit_data.json` (prior cell matrix); `_phase1_recalc.json` → `company_eligibility`, `metric_eligibility`.

## Construction rules

1. Current-period rows only (`analysis_value_pkr` usable).  
2. Key = `(company_id, reporting_basis, financial_year)`.  
3. Never merge bases across years.  
4. Metric presence evaluated independently (metric-level eligibility).

## Headline coverage (recalculated)

| Scope | Result |
|---|---|
| Research universe | 34 companies |
| CCAI selectable | 33 |
| Tracks with ≥2 consecutive years on `revenue` | 35 |
| Tracks with ≥5 consecutive years on `revenue` | 16 |
| Cross-statement fully eligible companies | 8 (13 basis tracks) |
| PDF allowlist on disk | 122 / 122 |

## Matrix artifacts

| Artifact | Contents |
|---|---|
| `_phase1_recalc.json` `company_eligibility` | Per company×basis: IS/BS/CF/cross bands + consecutive year runs |
| `_phase1_recalc.json` `metric_eligibility` | Per metric×company×basis: eligible_2/3/5 |
| `_audit_data.json` `metric_availability_matrix_eligible3` | Dense cell matrix for earlier ≥3 eligible tracks |

## Interpretation

Coverage is **adequate for a scoped MVP**, not for claiming complete selectable-universe readiness. Prefer company×basis×metric cells over binary company pass/fail.
