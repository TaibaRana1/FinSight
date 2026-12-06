# 3. Statistical Detection Methodology

## Primary detector

**Modified Z-score** (Iglewicz & Hoaglin, 1993) on company-specific historical YoY feature values:

\[
M = 0.6745 \cdot (x - \mathrm{median}) / \mathrm{MAD}_{eff}
\]

## Why not raw |% change|?

A large percentage move (e.g. +123%) can be ordinary for a volatile series or the first observed pair. Phase 2 **never** classifies on |percentage_change| alone.

## MAD materiality floor

Short near-identical histories produce tiny MAD and explosive \(M\) for ordinary noise. Effective MAD:

| Feature | Floor |
|---|---|
| `pct_change` | max(MAD, **1.0** percentage point) |
| `abs_change` | max(MAD, max(1.0, 0.01·\|median\|)) |

## Secondary signals

- **Persistence:** same direction as prior year noted in `detection_reason` when already WATCH/ANOMALOUS — does not alone create ANOMALOUS.
- **Trend levels:** not used as primary detectors in Phase 2 (reserved for later refinement).

## Methods observed on Tier A run

- `modified_z_pct_change_mad` (347 records)
- `modified_z_abs_change_mad` (95 records)
