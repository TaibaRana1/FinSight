# 4. Calculation Methodology

Implemented in `scripts/cause_identification/change_detection.py`.

## Inputs

Pair of consecutive-year current-period observations on the same:

- `company_id`
- `reporting_basis`
- `standardized_metric_name`

Values: `analysis_value_pkr` (absolute PKR).

## Formulas

Let \(P\) = previous value, \(C\) = current value.

| Output | Formula / rule |
|---|---|
| Absolute change | \(C - P\) when both non-null |
| Percentage change | \(((C - P) / P) \times 100\) when \(P \neq 0\) |
| Percentage when \(P = 0\) | **Undefined** (`null`); status `ABSOLUTE_ONLY_ZERO_PRIOR` |
| Direction | INCREASE / DECREASE / UNCHANGED from absolute change sign |
| Trend window | Full consecutive run values attached for context (≥2 years) |

## Negative priors

Percentage still uses signed \(P\). Status becomes `OK_NEGATIVE_PRIOR` with an interpretive note. Absolute change remains authoritative.

## Rejections (no misleading %)

| Condition | `calculation_status` |
|---|---|
| Basis mismatch | `REJECTED_INCOMPATIBLE_BASIS` |
| Non-consecutive years | `REJECTED_NON_CONSECUTIVE_YEARS` |
| Null value | `REJECTED_NULL_VALUE` |

## Restatements

CMP / restated comparative rows are not used as series points. If a CUR row carries a restatement flag, the stored analysis value is used **as-is** with a note — no silent correction.

## Units

Compared values are always `analysis_value_pkr`. Output `unit` is `analysis_value_pkr`. Original presentation units are retained under `source_reference.previous_original_unit` / `current_original_unit`.
