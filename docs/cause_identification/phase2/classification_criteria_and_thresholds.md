# 5. Classification Criteria and Thresholds

| Class | Criteria |
|---|---|
| `NOT_EVALUABLE` | Phase 1 status not in evaluable set; missing absolute change; unsupported metric |
| `INSUFFICIENT_HISTORY` | &lt; 2 prior feature observations for the chosen method |
| `NORMAL` | \|M\| &lt; metric `watch_modified_z` (with MAD_eff) |
| `WATCH` | `watch_modified_z` ≤ \|M\| &lt; `anomaly_modified_z`, **or** would-be ANOMALOUS with only 2 priors |
| `ANOMALOUS` | \|M\| ≥ `anomaly_modified_z` **and** ≥ 3 prior feature observations |

## Empirically grounded defaults

- Outlier literature cutoff ≈ **3.5** modified Z (Iglewicz & Hoaglin).
- Watch band starts at **2.0** (or family-specific 1.8–2.5).
- ANOMALOUS requires **n_prior ≥ 3** to avoid over-claiming on thin MAD estimates.
- Volatile BS/cash/debt families use higher cutoffs (2.5 / 4.0).

## Explicit non-rules

- \|percentage_change\| &gt; X → anomaly (**forbidden**)
- Increase → negative / Decrease → positive (**forbidden**; interpretation notes only)
