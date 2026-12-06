# 5. Historical Comparability Assessment

## Consecutive comparable annual periods

Computed per `(company_id, reporting_basis)` on usable CUR target metrics (`_phase1_recalc.json`).

| Depth | Example outcome |
|---|---|
| ≥2 consecutive | Broad across many metrics (e.g. revenue: 35 tracks) |
| ≥3 consecutive | Core of Tier B (e.g. revenue: 26 tracks) |
| ≥5 consecutive | Tier A density (e.g. revenue: 16 tracks; cross-full companies: 8) |

## Checklist results

| Check | Finding | Engine rule |
|---|---|---|
| 1. Standalone vs consolidated | Bases labeled `separate` / `consolidated` / `unconsolidated` | Never mix in one series |
| 2. Separate vs consolidated labels | Present as distinct tracks (e.g. KTML, NCL, NML dual) | User/API picks one |
| 3. Currency consistency | Analysis field is PKR-normalized | Use `analysis_value_pkr` only |
| 4. Unit scale (thousands/millions) | Absorbed into analysis PKR | Do not mix `original_value_numeric` |
| 5. Fiscal year-end differences | `fiscal_year_end_date` varies by issuer | Within-company YoY only for v1 |
| 6. Restated historical figures | CMP / restatement flags; CUR restated counter low in prior scan | Exclude CMP from bridges |
| 7. Missing reporting periods | Common outside Tier A/B | Metric-level skip, not silent fill |
| 8. Duplicate observations | 9 CUR key collisions in prior audit | Deterministic observation pick |
| 9. Zero / null values | 744 null analysis CUR in prior scan; zeros rare | Exclude nulls; safe % rules for zero prior |
| 10. Negative values | 1095 CUR negatives (valid for CF/costs) | Preserve sign |
| 11. Inconsistent metric definitions | Alias set required (PAT, LTD, distribution) | Config aliases + disclose |
| 12. Incomplete cash flow | Fewer fully eligible CF companies than IS | Family-level eligibility |

## Company-by-year comparability

See `company_eligibility[].years_any_target` and `*.run` arrays in `_phase1_recalc.json`.  
**Forbidden:** silently combining incompatible observations across basis, period role, or unit fields.
