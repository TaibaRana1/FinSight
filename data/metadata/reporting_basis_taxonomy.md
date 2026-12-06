# Reporting-basis taxonomy (Phase 5)

## Purpose

Keep PSX face-statement figures comparable without silently mixing entity scopes.

## Canonical `statement_basis` values

| Value | Meaning | When assigned |
| --- | --- | --- |
| `unconsolidated` | Parent-company financial statements explicitly labeled **Unconsolidated** | Title/header contains `unconsolidated` |
| `consolidated` | Group financial statements explicitly labeled **Consolidated** | Title/header matches consolidated (not preceded by `un`) |
| `separate` | Standalone / company financial statements **without** an unconsolidated/consolidated qualifier | Default when neither marker is present |

## Standardization rules

1. **Do not merge** `separate`, `unconsolidated`, and `consolidated` amounts into one series.
2. Preserve the **original reported basis** in `statement_basis` exactly as detected from the face title.
3. Keep a parallel **standardized item name** (`standardized_item_name`) independent of basis.
4. If a report publishes both unconsolidated and consolidated faces, extract **both** and retain both in the observations table.
5. When unconsolidated faces exist, a bare “Statement of …” title that is clearly the unconsolidated set may be remapped by the page finder using neighboring headings; otherwise it remains `separate`.
6. Informational validation flag `basis_value_divergence` records material differences between consolidated and standalone amounts for the same item/period — for analyst awareness only, not auto-correction.

## Analytical guidance

- Cross-sectional models should filter to one basis (commonly unconsolidated/separate for single-entity analysis, consolidated for group analysis).
- Do not treat `separate` and `unconsolidated` as identical without checking the issuer’s labeling convention for that report year.
